# -*- coding: utf-8 -*-
"""
seal_core.py — 篆体字本地渲染核心模块

数据来源：本地 clone 的 Zhuantizi 仓库 (D:/DiskD/GitHub/Zhuantizi)
  - 字体: fonts/ChongXiSmallSeal.otf (崇羲篆体, 主) + fonts/LXGWSeal-Regular.ttf (霞鹜篆书, 备用)
  - 字典: data/seal-chars.json (崇羲篆体收录字表)
完全离线，不访问任何网络。

简 -> 繁 映射（崇羲篆体把部分简体放在繁体码位，参考 Zhuantizi/js/app.js）
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

# ---- 路径 ----
ZHUAN_DIR = "D:/DiskD/GitHub/Zhuantizi"
MAIN_FONT = os.path.join(ZHUAN_DIR, "fonts", "ChongXiSmallSeal.otf")
FALLBACK_FONT = os.path.join(ZHUAN_DIR, "fonts", "LXGWSeal-Regular.ttf")
SEAL_DICT_JSON = os.path.join(ZHUAN_DIR, "data", "seal-chars.json")

# ---- 简 -> 繁 映射（与 Zhuantizi/js/app.js 保持一致） ----
SIMP_TO_TRAD = {
    '杨':'楊','万':'萬','贵':'貴','华':'華','龙':'龍','风':'風',
    '寿':'壽','刘':'劉','车':'車','马':'馬','鸟':'鳥','鱼':'魚',
    '国':'國','学':'學','门':'門','开':'開','关':'關','长':'長',
    '东':'東','乐':'樂','书':'書','云':'雲','电':'電','见':'見',
    '现':'現','场':'場','头':'頭','实':'實','专':'專','业':'業',
    '义':'義','仪':'儀','两':'兩','严':'嚴','丧':'喪','个':'個',
    '从':'從','众':'眾','伞':'傘','币':'幣','后':'後','向':'嚮',
    '冲':'衝','决':'決','冻':'凍','况':'況','准':'準','凉':'涼',
    '减':'減','几':'幾','凤':'鳳','凭':'憑','凯':'凱','击':'擊',
    '毂':'轂','轧':'軋','轨':'軌','轩':'軒','转':'轉','轮':'輪',
    '轰':'轟','软':'軟','载':'載','辅':'輔','轻':'輕','辈':'輩',
    '辉':'輝','边':'邊','过':'過','进':'進','远':'遠','违':'違',
    '连':'連','运':'運','递':'遞','适':'適','选':'選','逊':'遜',
    '达':'達','迁':'遷','迈':'邁','迎':'迎','返':'返','还':'還',
    '近':'近','这':'這','迟':'遲','误':'誤','诱':'誘','说':'說',
    '读':'讀','设':'設','许':'許','论':'論','语':'語','请':'請',
    '诸':'諸','诺':'諾','谋':'謀','谱':'譜','识':'識','词':'詞',
    '译':'譯','诗':'詩','诚':'誠','话':'話','诞':'誕','询':'詢',
    '该':'該','详':'詳','诧':'詬','诽':'誹','评':'評','诅':'詛',
    '调':'調','谐':'諧','谭':'譚','谍':'諜','谎':'謊','谓':'謂',
    '谗':'讒','谢':'謝','谣':'謠','赠':'贈','赎':'贖','赏':'賞',
    '賓':'宾','质':'質','跑':'跑','购':'購','贮':'貯','贸':'貿',
    '货':'貨','贯':'貫','贱':'賤','贴':'貼','赖':'賴','赧':'赧',
    '赘':'贅','赛':'賽','赞':'贊','赢':'贏','赣':'贛','跃':'躍',
    '跺':'跺','距':'距','跟':'跟','跪':'跪','路':'路','踊':'踴',
    '踏':'踏','蹂':'蹂','蹑':'蹑','蹒':'蹒','蹙':'蹙','蹩':'蹩',
    '蹬':'蹬','蹭':'蹭','蹇':'蹇','邂':'邂','遵':'遵','避':'避',
    '邀':'邀','邃':'邃','邈':'邈',
}


def check_env():
    """确认 Zhuantizi 仓库与字体存在，缺失则抛错提示先 clone。"""
    if not os.path.isdir(ZHUAN_DIR):
        raise FileNotFoundError(
            f"未找到本地 Zhuantizi 仓库: {ZHUAN_DIR}\n"
            f"请先执行: git clone https://github.com/idea2realClaw/Zhuantizi.git D:/DiskD/GitHub/Zhuantizi"
        )
    if not os.path.exists(MAIN_FONT):
        raise FileNotFoundError(f"未找到篆体字体: {MAIN_FONT}")


_seal_set = None
_sized_cache = {}


def load_seal_dict():
    """加载崇羲篆体收录字集合（繁体码位字）。"""
    global _seal_set
    if _seal_set is not None:
        return _seal_set
    s = set()
    if os.path.exists(SEAL_DICT_JSON):
        import json
        try:
            with open(SEAL_DICT_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
            for item in data:
                c = item.get("c")
                if c:
                    s.add(c)
        except Exception as e:
            print(f"  [警告] 读取 seal-chars.json 失败: {e}")
    _seal_set = s
    return s


def _render(ch, font_path, size, color):
    """用指定字体把单字渲染到 size x size 透明画布，返回 RGBA Image。"""
    fs = int(size * 0.72)
    key = (font_path, fs)
    f = _sized_cache.get(key)
    if f is None:
        f = ImageFont.truetype(font_path, fs)
        _sized_cache[key] = f
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((size // 2, size // 2), ch, font=f, fill=color, anchor="mm")
    return img


def _is_empty(img, thr=8):
    alpha = img.split()[3]
    w, h = img.size
    step = 2
    cnt = sum(1 for y in range(0, h, step) for x in range(0, w, step) if alpha.getpixel((x, y)) > thr)
    return cnt < 10


def to_trad(ch):
    """简体转繁体（用于匹配篆体字体码位）。"""
    return SIMP_TO_TRAD.get(ch, ch)


def render_char(ch, size, color):
    """
    渲染单个汉字的篆体字形。
    返回 (RGBA Image, trad_char, status)
      status: 'seal' 成功取得篆体 / 'fallback_seal' 备用字体 / 'missing' 暂无篆形(返回 None)
    """
    trad = to_trad(ch)
    # 1) 主字体
    img = _render(trad, MAIN_FONT, size, color)
    if not _is_empty(img):
        return img, trad, "seal"
    # 2) 备用字体
    img2 = _render(trad, FALLBACK_FONT, size, color)
    if not _is_empty(img2):
        return img2, trad, "fallback_seal"
    # 3) 字典也未收录 -> 暂无篆形
    return None, trad, "missing"
