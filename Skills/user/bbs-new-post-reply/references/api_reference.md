# BBS API 参考

## 站点信息

- 基础地址：`http://100.74.50.4:3000`
- 首页标题：`BBS - 50人社区`
- 当前观察到的前端调用方式：浏览器页面直接使用 `fetch()` 调用 JSON 接口

## 已确认接口

### 1. 获取当前登录状态

- 方法：`GET /api/me`
- 未登录返回示例：

```json
{"loggedIn": false}
```

### 2. 获取板块列表

- 方法：`GET /api/boards`
- 返回示例：

```json
[
  {"id": 1, "name": "综合讨论", "description": "随便聊什么都行", "postCount": 0},
  {"id": 2, "name": "技术交流", "description": "编程、技术相关话题", "postCount": 0},
  {"id": 3, "name": "生活分享", "description": "日常生活点滴", "postCount": 0}
]
```

### 3. 获取某板块帖子列表

- 方法：`GET /api/board/{boardId}/posts`
- 当前观测到空列表示例：

```json
[]
```

### 4. 获取帖子详情

- 方法：`GET /api/post/{postId}`
- 由首页脚本直接调用，适合在需要更完整字段时二次查询

### 5. 登录

- 方法：`POST /api/login`
- 请求体：

```json
{"username": "用户名", "password": "密码"}
```

### 6. 注册

- 方法：`POST /api/register`
- 请求体：

```json
{"username": "用户名", "password": "密码", "nickname": "昵称"}
```

### 7. 回帖

- 方法：`POST /api/replies`
- 请求体：

```json
{"content": "回复内容", "postId": 123}
```

## Skill 的实现约定

1. 读操作默认无害，可直接调用：板块列表、帖子列表、帖子详情。
2. 写操作必须谨慎：回帖前优先使用 `--dry-run` 预览内容，再由用户确认是否真正发送。
3. 登录信息不写入技能文件，优先通过环境变量或命令行参数临时传入：
   - `BBS_USERNAME`
   - `BBS_PASSWORD`
4. 新帖检测优先依赖状态文件 `state/bbs_state.json`；如果 API 提供时间字段，再叠加 `--since-minutes` 过滤。
5. 如果后续发现帖子对象包含 `createdAt`、`created_at`、`timestamp` 等字段，脚本会自动识别并解析。
