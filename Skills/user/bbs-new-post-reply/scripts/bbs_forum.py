#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

DEFAULT_BASE_URL = os.environ.get("BBS_BASE_URL", "http://100.74.50.4:3000")
DEFAULT_STATE_FILE = Path(__file__).resolve().parents[1] / "state" / "bbs_state.json"
DEFAULT_TIMEOUT = int(os.environ.get("BBS_TIMEOUT", "20"))
TIME_CANDIDATE_KEYS = (
    "createdAt",
    "created_at",
    "createdTime",
    "created_time",
    "timestamp",
    "time",
    "updatedAt",
    "updated_at",
)


class SkillError(RuntimeError):
    pass


class SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def normalize_base_url(url: str) -> str:
    return url.rstrip("/")


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_text_arg(text: str | None, text_file: str | None) -> str:
    if text:
        return text
    if text_file:
        return Path(text_file).read_text(encoding="utf-8").strip()
    raise SkillError("请提供 --content 或 --content-file")


def parse_datetime(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1_000_000_000_000:
            ts = ts / 1000
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        if raw.isdigit():
            return parse_datetime(int(raw))
        raw = raw.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(raw)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            pass
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M",
        ):
            try:
                return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def guess_post_datetime(post: dict[str, Any]) -> tuple[datetime | None, str | None]:
    for key in TIME_CANDIDATE_KEYS:
        dt = parse_datetime(post.get(key))
        if dt is not None:
            return dt, key
    return None, None


def ensure_state_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            json.dumps(
                {"seen_post_ids": [], "replied_post_ids": [], "last_scan_at": None},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )


def load_state(path: Path) -> dict[str, Any]:
    ensure_state_file(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SkillError(f"状态文件损坏：{path}\n{exc}") from exc


def save_state(path: Path, state: dict[str, Any]) -> None:
    seen = list(dict.fromkeys(str(x) for x in state.get("seen_post_ids", [])))[:5000]
    replied = list(dict.fromkeys(str(x) for x in state.get("replied_post_ids", [])))[:5000]
    payload = {
        "seen_post_ids": seen,
        "replied_post_ids": replied,
        "last_scan_at": state.get("last_scan_at"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def mark_state(state: dict[str, Any], *, seen_ids: list[str] | None = None, replied_ids: list[str] | None = None) -> dict[str, Any]:
    seen = list(state.get("seen_post_ids", []))
    replied = list(state.get("replied_post_ids", []))
    if seen_ids:
        seen.extend(str(x) for x in seen_ids)
    if replied_ids:
        replied.extend(str(x) for x in replied_ids)
    state["seen_post_ids"] = list(dict.fromkeys(seen))[-5000:]
    state["replied_post_ids"] = list(dict.fromkeys(replied))[-5000:]
    state["last_scan_at"] = iso_now()
    return state


class BBSClient:
    def __init__(self, base_url: str, timeout: int = DEFAULT_TIMEOUT) -> None:
        self.base_url = normalize_base_url(base_url)
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "WorkBuddy-BBS-Skill/1.0",
                "Accept": "application/json, text/plain, */*",
            }
        )

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        resp = self.session.request(method=method, url=self._url(path), timeout=self.timeout, **kwargs)
        resp.raise_for_status()
        text = resp.text.strip()
        if not text:
            return {}
        ctype = resp.headers.get("content-type", "")
        if "json" in ctype.lower() or text.startswith("{") or text.startswith("["):
            return resp.json()
        return text

    def me(self) -> dict[str, Any]:
        data = self._request("GET", "/api/me")
        return data if isinstance(data, dict) else {"raw": data}

    def login(self, username: str, password: str) -> dict[str, Any]:
        data = self._request("POST", "/api/login", json={"username": username, "password": password})
        if isinstance(data, dict) and data.get("success"):
            return data
        message = data.get("error") if isinstance(data, dict) else str(data)
        raise SkillError(f"登录失败：{message}")

    def ensure_login(self, username: str | None, password: str | None) -> dict[str, Any]:
        me = self.me()
        if me.get("loggedIn"):
            return me
        if not username or not password:
            raise SkillError("回帖需要登录。请通过参数或环境变量提供 BBS_USERNAME / BBS_PASSWORD")
        self.login(username, password)
        me = self.me()
        if not me.get("loggedIn"):
            raise SkillError("登录接口返回成功，但当前会话仍未登录")
        return me

    def get_boards(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/api/boards")
        if not isinstance(data, list):
            raise SkillError(f"板块接口返回异常：{data}")
        return data

    def get_board_posts(self, board_id: int) -> list[dict[str, Any]]:
        data = self._request("GET", f"/api/board/{board_id}/posts")
        if not isinstance(data, list):
            raise SkillError(f"帖子列表接口返回异常：{data}")
        return data

    def get_post(self, post_id: int) -> dict[str, Any]:
        data = self._request("GET", f"/api/post/{post_id}")
        if not isinstance(data, dict):
            raise SkillError(f"帖子详情接口返回异常：{data}")
        return data

    def reply(self, post_id: int, content: str) -> dict[str, Any]:
        data = self._request("POST", "/api/replies", json={"content": content, "postId": post_id})
        if isinstance(data, dict) and data.get("success"):
            return data
        message = data.get("error") if isinstance(data, dict) else str(data)
        raise SkillError(f"回帖失败：{message}")


def choose_boards(boards: list[dict[str, Any]], board_id: int | None, board_name: str | None) -> list[dict[str, Any]]:
    if board_id is None and not board_name:
        return boards
    matched: list[dict[str, Any]] = []
    if board_id is not None:
        matched = [board for board in boards if int(board.get("id", -1)) == board_id]
    elif board_name:
        keyword = board_name.strip().lower()
        matched = [board for board in boards if keyword in str(board.get("name", "")).lower()]
    if not matched:
        raise SkillError("没有找到匹配的板块，请先运行 boards 查看可用板块")
    return matched


def normalize_post(post: dict[str, Any], board: dict[str, Any], base_url: str) -> dict[str, Any]:
    post_id = post.get("id") or post.get("postId") or post.get("post_id")
    dt, dt_key = guess_post_datetime(post)
    author = (
        post.get("authorNickname")
        or post.get("nickname")
        or post.get("author")
        or post.get("username")
        or post.get("user")
        or "未知"
    )
    normalized = {
        "id": int(post_id) if str(post_id).isdigit() else post_id,
        "title": post.get("title") or post.get("subject") or f"帖子 {post_id}",
        "content": post.get("content") or post.get("excerpt") or "",
        "author": author,
        "board_id": board.get("id"),
        "board_name": board.get("name"),
        "post_url": f"{normalize_base_url(base_url)}/api/post/{post_id}",
        "raw": post,
        "datetime_field": dt_key,
        "created_at": dt.isoformat() if dt else None,
    }
    return normalized


def collect_posts(client: BBSClient, board_id: int | None, board_name: str | None) -> list[dict[str, Any]]:
    boards = choose_boards(client.get_boards(), board_id, board_name)
    all_posts: list[dict[str, Any]] = []
    for board in boards:
        for post in client.get_board_posts(int(board["id"])):
            all_posts.append(normalize_post(post, board, client.base_url))
    all_posts.sort(key=lambda item: ((item.get("created_at") or ""), str(item.get("id") or "")), reverse=True)
    return all_posts


def filter_new_posts(posts: list[dict[str, Any]], state: dict[str, Any], since_minutes: int | None, include_seen: bool) -> list[dict[str, Any]]:
    seen_ids = {str(x) for x in state.get("seen_post_ids", [])}
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=since_minutes) if since_minutes else None
    result: list[dict[str, Any]] = []
    for post in posts:
        post_id = str(post.get("id"))
        if not include_seen and post_id in seen_ids:
            continue
        created_at = parse_datetime(post.get("created_at"))
        if cutoff and created_at is not None and created_at < cutoff:
            continue
        result.append(post)
    return result


def render_template(template: str, post: dict[str, Any]) -> str:
    payload = SafeDict(
        title=post.get("title", ""),
        author=post.get("author", ""),
        board_name=post.get("board_name", ""),
        board_id=post.get("board_id", ""),
        post_id=post.get("id", ""),
        post_url=post.get("post_url", ""),
        created_at=post.get("created_at", ""),
        content=post.get("content", ""),
    )
    return template.format_map(payload).strip()


def print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_boards(args: argparse.Namespace) -> int:
    client = BBSClient(args.base_url, timeout=args.timeout)
    boards = client.get_boards()
    if args.json:
        print_json(boards)
        return 0
    if not boards:
        print("暂无板块")
        return 0
    for board in boards:
        print(f"[{board.get('id')}] {board.get('name')} - {board.get('description', '')} (帖子数: {board.get('postCount', '未知')})")
    return 0


def cmd_new_posts(args: argparse.Namespace) -> int:
    client = BBSClient(args.base_url, timeout=args.timeout)
    state_path = Path(args.state_file)
    state = load_state(state_path)
    posts = collect_posts(client, args.board_id, args.board_name)
    posts = filter_new_posts(posts, state, args.since_minutes, args.include_seen)
    if args.limit:
        posts = posts[: args.limit]
    if args.mark_seen and posts:
        save_state(state_path, mark_state(state, seen_ids=[str(post["id"]) for post in posts]))
    if args.json:
        print_json(posts)
        return 0
    if not posts:
        print("没有发现符合条件的新帖子")
        return 0
    for post in posts:
        print(f"- 帖子ID: {post['id']}")
        print(f"  标题: {post['title']}")
        print(f"  板块: {post['board_name']} ({post['board_id']})")
        print(f"  作者: {post['author']}")
        if post.get("created_at"):
            print(f"  时间: {post['created_at']}  [{post.get('datetime_field')}]")
        print(f"  链接: {post['post_url']}")
        if post.get("content"):
            preview = str(post['content']).replace("\n", " ").strip()
            print(f"  内容预览: {preview[:120]}")
        print()
    return 0


def cmd_reply(args: argparse.Namespace) -> int:
    client = BBSClient(args.base_url, timeout=args.timeout)
    client.ensure_login(args.username, args.password)
    content = read_text_arg(args.content, args.content_file)
    if args.dry_run:
        payload = {"post_id": args.post_id, "content": content, "dry_run": True}
        print_json(payload) if args.json else print(f"[dry-run] 将回复帖子 {args.post_id}:\n{content}")
        return 0
    result = client.reply(args.post_id, content)
    state_path = Path(args.state_file)
    state = load_state(state_path)
    save_state(state_path, mark_state(state, seen_ids=[str(args.post_id)], replied_ids=[str(args.post_id)]))
    payload = {"success": True, "post_id": args.post_id, "response": result}
    print_json(payload) if args.json else print(f"已回复帖子 {args.post_id}")
    return 0


def cmd_auto_reply(args: argparse.Namespace) -> int:
    template = read_text_arg(args.content, args.content_file)
    client = BBSClient(args.base_url, timeout=args.timeout)
    state_path = Path(args.state_file)
    state = load_state(state_path)
    posts = collect_posts(client, args.board_id, args.board_name)
    posts = filter_new_posts(posts, state, args.since_minutes, include_seen=False)
    replied_ids = {str(x) for x in state.get("replied_post_ids", [])}
    posts = [post for post in posts if str(post.get("id")) not in replied_ids]
    if args.limit:
        posts = posts[: args.limit]
    if not posts:
        print("没有发现可自动回复的新帖子")
        return 0

    rendered: list[dict[str, Any]] = []
    for post in posts:
        rendered.append(
            {
                "post_id": post["id"],
                "title": post["title"],
                "board_name": post["board_name"],
                "content": render_template(template, post),
                "post_url": post["post_url"],
            }
        )

    if args.dry_run:
        payload = {"dry_run": True, "count": len(rendered), "replies": rendered}
        print_json(payload) if args.json else print_json(payload)
        return 0

    client.ensure_login(args.username, args.password)
    results: list[dict[str, Any]] = []
    for item in rendered:
        response = client.reply(int(item["post_id"]), item["content"])
        results.append({**item, "response": response})

    save_state(
        state_path,
        mark_state(
            state,
            seen_ids=[str(item["post_id"]) for item in rendered],
            replied_ids=[str(item["post_id"]) for item in rendered],
        ),
    )
    payload = {"success": True, "count": len(results), "results": results}
    print_json(payload) if args.json else print_json(payload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BBS 新帖查询与自动回帖工具")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="BBS 基础地址，默认读取 BBS_BASE_URL")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="HTTP 超时秒数")
    subparsers = parser.add_subparsers(dest="command", required=True)

    boards = subparsers.add_parser("boards", help="列出全部板块")
    boards.add_argument("--json", action="store_true", help="输出 JSON")
    boards.set_defaults(func=cmd_boards)

    new_posts = subparsers.add_parser("new-posts", help="查找新帖子")
    new_posts.add_argument("--board-id", type=int, help="只看指定板块 ID")
    new_posts.add_argument("--board-name", help="按板块名称模糊匹配")
    new_posts.add_argument("--since-minutes", type=int, help="只保留最近 N 分钟的帖子；若帖子没有时间字段，则仅依赖 state 过滤")
    new_posts.add_argument("--limit", type=int, default=20, help="最多返回多少条")
    new_posts.add_argument("--include-seen", action="store_true", help="包含已经在状态文件中记录过的帖子")
    new_posts.add_argument("--mark-seen", action="store_true", help="输出后把这些帖子记为已读")
    new_posts.add_argument("--state-file", default=str(DEFAULT_STATE_FILE), help="状态文件路径")
    new_posts.add_argument("--json", action="store_true", help="输出 JSON")
    new_posts.set_defaults(func=cmd_new_posts)

    reply = subparsers.add_parser("reply", help="回复指定帖子")
    reply.add_argument("--post-id", type=int, required=True, help="目标帖子 ID")
    reply_group = reply.add_mutually_exclusive_group(required=True)
    reply_group.add_argument("--content", help="回复内容")
    reply_group.add_argument("--content-file", help="从文件读取回复内容")
    reply.add_argument("--username", default=os.environ.get("BBS_USERNAME"), help="登录用户名，默认读取 BBS_USERNAME")
    reply.add_argument("--password", default=os.environ.get("BBS_PASSWORD"), help="登录密码，默认读取 BBS_PASSWORD")
    reply.add_argument("--state-file", default=str(DEFAULT_STATE_FILE), help="状态文件路径")
    reply.add_argument("--dry-run", action="store_true", help="只预览，不真正回帖")
    reply.add_argument("--json", action="store_true", help="输出 JSON")
    reply.set_defaults(func=cmd_reply)

    auto_reply = subparsers.add_parser("auto-reply", help="查找新帖子并按模板自动回帖")
    auto_reply.add_argument("--board-id", type=int, help="只看指定板块 ID")
    auto_reply.add_argument("--board-name", help="按板块名称模糊匹配")
    auto_reply.add_argument("--since-minutes", type=int, help="只处理最近 N 分钟的新帖")
    auto_reply.add_argument("--limit", type=int, default=10, help="最多自动处理多少条")
    auto_reply_group = auto_reply.add_mutually_exclusive_group(required=True)
    auto_reply_group.add_argument("--content", help="回复模板，支持 {title} {author} {board_name} {post_id} {post_url} 等占位符")
    auto_reply_group.add_argument("--content-file", help="从文件读取回复模板")
    auto_reply.add_argument("--username", default=os.environ.get("BBS_USERNAME"), help="登录用户名，默认读取 BBS_USERNAME")
    auto_reply.add_argument("--password", default=os.environ.get("BBS_PASSWORD"), help="登录密码，默认读取 BBS_PASSWORD")
    auto_reply.add_argument("--state-file", default=str(DEFAULT_STATE_FILE), help="状态文件路径")
    auto_reply.add_argument("--dry-run", action="store_true", help="先预览匹配的新帖与生成的回复内容")
    auto_reply.add_argument("--json", action="store_true", help="输出 JSON")
    auto_reply.set_defaults(func=cmd_auto_reply)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except requests.HTTPError as exc:
        response_text = exc.response.text if exc.response is not None else ""
        print(f"HTTP 请求失败：{exc}\n{response_text}", file=sys.stderr)
        return 1
    except SkillError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
