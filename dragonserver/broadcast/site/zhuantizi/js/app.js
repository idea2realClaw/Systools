// ============================================================
// 多风格字体生成器（篆体 / 草书 / 金文 / 甲骨文）
// 增强：智能简繁映射 + 逐字判断 + 缺字留空 + 每风格两级字库懒加载（常用字 / 高清全集）
// ------------------------------------------------------------
// 所有字体均为【繁体编码】（cmap 以繁体码点为主），应用层统一把简体输入转繁体、
// 用繁体码点绘制，与篆体原始管线一致。篆体行为保持与原版完全相同。
// 全部四种风格：页面打开先加载「低分辨率常用字(最常用的500字)」档（篆体→草书→金文→甲骨文 顺序）；
// 高清全集推迟到点击「生成高清图」时按需加载。已移除「补齐字库(rest)」，字库以 .woff2 原样下发。
// ============================================================

(function () {
  'use strict';

  // ---- 各风格配置 ----
  // 两级架构：mini=低分常用字(500字) + full=高清全集；不再使用补齐档(rest)
  const STYLES = {
    zhuan: {
      label: '篆体字',
      families: { mini: 'ChongXiMini', full: 'ChongXiSmallSeal' },
      urls: {
        mini: 'fonts/ChongXiSmallSeal.mini.woff2',
        full: 'fonts/ChongXiSmallSeal.full.woff2'
      },
      data: { covered: 'data/seal-covered.json', mini: 'data/seal-mini.json' },
      credit: '篆体：<a href="https://xiaoxuetong.org/" target="_blank" rel="noopener">崇羲篆体</a>（小学堂，CC-BY-ND）'
    },
    cao: {
      label: '草书',
      families: { mini: 'CaoShuMini', full: 'CaoShuFull' },
      urls: {
        mini: 'fonts/CaoShu.mini.woff2',
        full: 'fonts/CaoShu.full.woff2'
      },
      data: { covered: 'data/cao-covered.json', mini: 'data/cao-mini.json' },
      credit: '草书：mikhailcai 草书（作者放弃版权 / 免费商用）'
    },
    jin: {
      label: '金文',
      families: { mini: 'JinWenMini', full: 'JinWen' },
      urls: { mini: 'fonts/JinWen.mini.woff2', full: 'fonts/JinWen.full.woff2' },
      data: { covered: 'data/jin-covered.json', mini: 'data/jin-mini.json' },
      credit: '金文：书体坊金文大篆'
    },
    jia: {
      label: '甲骨文',
      families: { mini: 'JiaGuWenMini', full: 'JiaGuWen' },
      urls: { mini: 'fonts/JiaGuWen.mini.woff2', full: 'fonts/JiaGuWen.full.woff2' },
      data: { covered: 'data/jia-covered.json', mini: 'data/jia-mini.json' },
      credit: '甲骨文：方正甲骨文（方正五大免费商用字体之一）'
    }
  };
  const STYLE_ORDER = ['zhuan', 'cao', 'jin', 'jia'];

  // ---- 内置兜底简繁映射（data/simp_to_trad.json 加载后优先覆盖）----
  const FALLBACK_S2T = Object.freeze({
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
  });

  // ---- 运行时数据 ----
  let SMART_TRAD = null;       // { 简: 繁 } 智能映射（仅对篆体有益的转换）
  let S2T_COMPLETE = null;     // { 简: 繁 } 完整简繁映射
  let SEAL_ONLINE = null;      // { char: {path, kind} } 在线篆体图像（仅篆体用）
  const SEAL_IMG_CACHE = {};   // { char: HTMLImageElement }
  const styleState = {};       // id -> { dataReady, miniReady, fullReady, fontsStarted, liveRendered, pendingHiRes, miniPct, fullPct }
  const styleData = {};        // id -> { covered:Set, mini:Set }
  STYLE_ORDER.forEach(id => {
    styleState[id] = { dataReady: false, miniReady: false, miniFailed: false,
      fullReady: false, fontsStarted: false, liveRendered: false, pendingHiRes: false,
      miniPct: 0, fullPct: 0 };
  });
  let currentStyle = 'zhuan';
  const LS_KEY = 'zhuantizi.input.v1';
  const LS_STYLE = 'zhuantizi.style.v1';

  const $ = (s) => document.querySelector(s);

  // ---- 加载字库元数据（覆盖集）----
  async function loadAllData() {
    await Promise.all(STYLE_ORDER.map(async (id) => {
      const cfg = STYLES[id];
      const [cov, mini] = await Promise.all([
        fetch(cfg.data.covered).then(r => r.json()).catch(() => []),
        cfg.data.mini ? fetch(cfg.data.mini).then(r => r.json()).catch(() => []) : Promise.resolve([])
      ]);
      const covered = new Set(cov);
      const miniSet = new Set(mini);
      styleData[id] = { covered, mini: miniSet };
      styleState[id].dataReady = true;
    }));
    // 在线篆图（仅篆体）
    try {
      const online = await fetch('data/seal-online.json').then(r => r.json()).catch(() => null);
      if (online) SEAL_ONLINE = online;
    } catch (e) {}
    try {
      const trad = await fetch('data/simp_to_trad.json').then(r => r.json()).catch(() => null);
      if (trad) SMART_TRAD = trad;
    } catch (e) {}
    try {
      const tradFull = await fetch('data/s2t-complete.json').then(r => r.json()).catch(() => null);
      if (tradFull) S2T_COMPLETE = tradFull;
    } catch (e) {}
  }

  const isCJK = (ch) => /[㐀-鿿]/.test(ch);

  /** 简→繁（仅转换“原字不在库、繁体在库”的字，避免误转） */
  function toSealText(text) {
    const map = S2T_COMPLETE || SMART_TRAD || FALLBACK_S2T;
    return text.replace(/[㐀-鿿]/g, (ch) => map[ch] || ch);
  }

  /** 该字是否有对应字体字形（覆盖集）；非汉字一律视为有 */
  function hasGlyph(orig, D) {
    if (!isCJK(orig)) return true;
    return D.covered ? D.covered.has(orig) : true;
  }

  /** 实时预览档逐字可用性：常用字需 miniReady；否则该字暂不可绘（无补齐档） */
  function charAvailable(orig, mode, D, s) {
    if (mode === 'full') return D.covered ? D.covered.has(orig) : true;
    if (mode === 'miniFull') return D.mini ? D.mini.has(orig) : true;
    // 'live'：仅常用字库一档，必须等 miniReady 才绘（避免用兜底字体冒充）
    if (D.mini && D.mini.has(orig) && s.miniReady) return true;
    return false;
  }

  /** 该字是否“真正无字形”（应留空并计入图例）；覆盖字但字库未加载完不算真正缺失 */
  function charTrulyMissing(orig, mode, D) {
    if (!isCJK(orig)) return false;
    if (mode === 'miniFull') return !(D.mini && D.mini.has(orig));
    return !(D.covered && D.covered.has(orig));
  }

  // ---- 字形度量缓存（行书/隶书拉伸用，本版未用但保留）----
  const _mcanvas = document.createElement('canvas');
  const _mctx = _mcanvas.getContext('2d', { willReadFrequently: true });
  const _gcache = {};
  function measureGlyph(ch, fontStr, S) {
    const key = ch + '|' + fontStr;
    if (_gcache[key]) return _gcache[key];
    _mcanvas.width = S; _mcanvas.height = S;
    _mctx.clearRect(0, 0, S, S);
    _mctx.font = fontStr;
    _mctx.textAlign = 'center';
    _mctx.textBaseline = 'middle';
    _mctx.fillStyle = '#000';
    _mctx.fillText(ch, S / 2, S / 2);
    const d = _mctx.getImageData(0, 0, S, S).data;
    let minx = S, miny = S, maxx = 0, maxy = 0, found = false;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        if (d[(y * S + x) * 4 + 3] > 16) {
          found = true;
          if (x < minx) minx = x; if (x > maxx) maxx = x;
          if (y < miny) miny = y; if (y > maxy) maxy = y;
        }
      }
    }
    const r = found ? { w: maxx - minx + 1, h: maxy - miny + 1 } : { w: S, h: S };
    _gcache[key] = r;
    return r;
  }

  // ---- 在线篆体图像：预加载 + 着色绘制（仅篆体）----
  function preloadSealImages() {
    if (!SEAL_ONLINE || Object.keys(SEAL_ONLINE).length === 0) return Promise.resolve();
    const entries = Object.entries(SEAL_ONLINE);
    return Promise.all(entries.map(([ch, info]) => {
      return new Promise((resolve) => {
        const img = new Image();
        let done = false;
        const finish = () => { if (!done) { done = true; SEAL_IMG_CACHE[ch] = img; resolve(); } };
        const giveup = () => { if (!done) { done = true; resolve(); } };
        img.onload = finish;
        img.onerror = giveup;
        // 离线兜底：单图最多等 5s，避免任何一张图（含本地 seal-images）卡住整个初始化
        setTimeout(giveup, 5000);
        img.src = info.path;
      });
    }));
  }

  function drawTintedImage(ctx, img, cx, cy, size, color) {
    const S = Math.max(img.width, img.height, 220);
    if (!_ocanvas) { _ocanvas = document.createElement('canvas'); _octx = _ocanvas.getContext('2d', { willReadFrequently: true }); }
    _ocanvas.width = img.width; _ocanvas.height = img.height;
    _octx.clearRect(0, 0, img.width, img.height);
    _octx.drawImage(img, 0, 0);
    const d = _octx.getImageData(0, 0, img.width, img.height).data;
    let cr = 0, cg = 0, cb = 0;
    if (color.startsWith('#') && color.length === 7) {
      cr = parseInt(color.slice(1, 3), 16); cg = parseInt(color.slice(3, 5), 16); cb = parseInt(color.slice(5, 7), 16);
    }
    for (let i = 0; i < d.length; i += 4) {
      const L = (d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114) / 255;
      const alpha = (1 - L) * 255;
      d[i] = cr; d[i + 1] = cg; d[i + 2] = cb; d[i + 3] = alpha;
    }
    _octx.putImageData(new ImageData(new Uint8ClampedArray(d), img.width, img.height), 0, 0);
    const target = size * 0.72;
    const scale = Math.min(target / img.width, target / img.height);
    const w = img.width * scale, h = img.height * scale;
    ctx.drawImage(_ocanvas, cx - w / 2, cy - h / 2, w, h);
  }
  let _ocanvas = null, _octx = null;

  // ============================================================
  // CORE RENDER — 逐字判断 有字形 / 缺字留空
  // ============================================================
  // 档位（均“缺字直接留空”，不使用任何兜底字库）：
  //   'live'    - 低分辨率实时预览：常用+非常用小字库，1/4 画布分辨率（仅高清字库未就绪时使用）
  //   'full'    - 高清档：全集字库全分辨率（高清字库就绪后，实时预览与按钮均用此档）
  //   'miniFull'- 高清按钮兜底：超小字库全分辨率（手机高清字库未就绪时按按钮仍可出高清图）
  function renderSeal(canvas, rawText, opts, mode, st, D) {
    const { charsPerCol, cellSize, fgColor, bgColor } = opts;
    const converted = toSealText(rawText);
    const N = rawText.length;
    const cols = Math.ceil(N / charsPerCol);
    const rows = charsPerCol;

    let res, familyName;
    if (mode === 'full') {            // 高清档：全集字库全分辨率
      res = 1; familyName = st.families.full;
    } else if (mode === 'miniFull') { // 高清按钮兜底：超小字库全分辨率
      res = 1; familyName = st.families.mini;
    } else {                          // 'live' 实时预览档：常用字库低分辨率 1/4 分辨率
      const fams = [st.families.mini];
      familyName = fams.join('","');
      res = 0.25;
    }
    const dw = cols * cellSize, dh = rows * cellSize;
    canvas.width = Math.max(1, Math.round(dw * res));
    canvas.height = Math.max(1, Math.round(dh * res));
    canvas.style.width = dw + 'px';
    canvas.style.height = dh + 'px';

    const ctx = canvas.getContext('2d');
    ctx.fillStyle = bgColor;
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.strokeStyle = 'rgba(0,0,0,0.06)';
    ctx.lineWidth = Math.max(0.5, 0.5 * res);
    for (let c = 0; c <= cols; c++) {
      ctx.beginPath(); ctx.moveTo(c * cellSize * res, 0); ctx.lineTo(c * cellSize * res, canvas.height); ctx.stroke();
    }
    for (let r = 0; r <= rows; r++) {
      ctx.beginPath(); ctx.moveTo(0, r * cellSize * res); ctx.lineTo(canvas.width, r * cellSize * res); ctx.stroke();
    }

    const px = Math.round(cellSize * 0.72 * res);
    // 严格单字体：不使用任何跨字体回退。LXGWSeal 实为“霞鹜篆书”，serif 为系统字体；
    // 一旦本风格字库未就绪就回退会冒充成篆书/楷书，故只用当前风格自己的家族名。
    const sealFont = `${px}px "${familyName}"`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    let charIdx = 0;
    const missingChars = [];

    for (let col = cols - 1; col >= 0 && charIdx < N; col--) {
      const cx = col * cellSize * res + (cellSize * res) / 2;
      for (let row = 0; row < rows && charIdx < N; row++, charIdx++) {
        const orig = rawText[charIdx];
        const glyph = converted[charIdx];
        const cy = row * cellSize * res + (cellSize * res) / 2;

        if (currentStyle === 'zhuan' && SEAL_ONLINE && SEAL_ONLINE[orig] && SEAL_IMG_CACHE[orig] && SEAL_IMG_CACHE[orig].complete) {
          drawTintedImage(ctx, SEAL_IMG_CACHE[orig], cx, cy, cellSize * res, fgColor);
        } else if (charAvailable(orig, mode, D, styleState[currentStyle])) {
          ctx.font = sealFont;
          ctx.fillStyle = fgColor;
          ctx.fillText(glyph, cx, cy);
        } else if (charTrulyMissing(orig, mode, D)) {
          missingChars.push(orig);
        } else {
          // 覆盖字但对应字库仍在后台加载（如非常用字库加载中）→ 暂留空，就绪后自动重绘补全
        }
      }
    }
    return { missingChars };
  }

  // ============================================================
  // GENERATOR
  // ============================================================
  function generateSealImage(silent, hiRes) {
    hiRes = !!hiRes;
    const id = currentStyle;
    const st = STYLES[id];
    const s = styleState[id];
    const D = styleData[id] || { covered: new Set(), mini: new Set() };

    const rawText = $('#input-text').value.replace(/[^\u3400-\u9fff]/g, '');
    const hint = $('#gen-hint');
    const canvas = $('#seal-canvas');
    const legend = $('#seal-legend');
    const actionBar = $('#action-bar');

    const U = st.urls || {};
    const hasMini = !!U.mini, hasFull = !!U.full;
    const miniReady = hasMini ? s.miniReady : true;
    let mode, ready;
    if (hasFull && s.fullReady) {
      mode = 'full'; ready = true;
    } else if (!hiRes) {
      mode = 'live'; ready = miniReady;
    } else if (miniReady) {
      mode = 'miniFull'; ready = true; s.pendingHiRes = true;
    } else {
      if (rawText) { s.pendingHiRes = true; updateHint(id); }
      return;
    }

    if (!s.dataReady) { updateHint(id); return; }
    if (mode === 'full') s.pendingHiRes = false;

    if (!rawText) {
      if (!silent) alert('请输入文字');
      canvas.width = 0; canvas.height = 0;
      hint.textContent = '请输入文字';
      hint.style.display = 'block';
      if (legend) legend.style.display = 'none';
      if (actionBar) actionBar.style.display = 'none';
      return;
    }

    updateHint(id);

    const opts = {
      charsPerCol: Math.max(1, parseInt($('#chars-per-col').value) || 4),
      cellSize: parseInt($('#cell-size').value) || 120,
      fgColor: $('#fg-color').value || '#000000',
      bgColor: $('#bg-color').value || '#FFF8E7'
    };

    const res = renderSeal(canvas, rawText, opts, mode, st, D);

    // 每次重新生成：重置缩放并刷新展示图（画布绘制结果拷贝到 <img>）
    resetView();
    updatePreviewImage();

    if (legend) {
      if (res.missingChars.length > 0) {
        legend.style.display = 'block';
        legend.innerHTML = `⚠️ 本图有 <b>${res.missingChars.length}</b> 字无${st.label}字形，已留空：` +
          `<span class="sub-chars">${res.missingChars.join(' ')}</span>`;
      } else {
        legend.style.display = 'none';
      }
    }

    $('#action-bar').style.display = 'flex';

    if (mode === 'miniFull') {
      hint.style.display = 'block';
      hint.textContent = `高清字库加载中，已用常用字库高清渲染（生僻字可能留空，就绪后自动升级）`;
    }
  }

  // 统一的加载提示
  function updateHint(id) {
    const st = STYLES[id];
    const s = styleState[id];
    const hint = $('#gen-hint');
    if (!hint) return;
    if (!s.dataReady) { hint.style.display = 'block'; hint.textContent = '字库数据加载中…'; return; }
    const hasMini = !!(st.urls && st.urls.mini);
    const pct = (v) => (v >= 100 ? 100 : Math.floor(v / 10) * 10);
    if (s.miniFailed && hasMini) {
      hint.style.display = 'block';
      hint.textContent = `${st.label}常用字库加载失败，请检查网络后刷新重试`;
      return;
    }
    if (!s.miniReady && hasMini) {
      hint.style.display = 'block';
      const sp = s.miniSpeed ? ' · ↓' + fmtSpeed(s.miniSpeed) : '';
      hint.textContent = `${st.label}常用字库加载中… ${pct(s.miniPct)}%${sp}`;
    } else if (!s.fullReady && (s.fullLoading || s.fullPct > 0)) {
      hint.style.display = 'block';
      hint.textContent = `高清${st.label}字库加载中… ${pct(s.fullPct)}%`;
    } else if (!s.fullReady) {
      hint.style.display = 'block';
      hint.textContent = `常用字库已就绪，点击「生成高清图」可下载高清字库`;
    } else {
      hint.style.display = 'none';
    }
  }

  function saveCanvas(canvas, format) {    if (!canvas.width || !canvas.height) { alert('请先生成图片'); return; }
    // 安卓离线 APK：WebView 不支持 blob 锚点下载，经 JS 桥直接存相册（线上无此对象则走原逻辑）
    if (window.AndroidBridge && window.AndroidBridge.saveImage) {
      try { window.AndroidBridge.saveImage(canvas.toDataURL('image/png')); } catch (e) {}
      return;
    }
    const mime = format === 'jpg' ? 'image/jpeg' : 'image/png';
    const quality = format === 'jpg' ? 0.92 : undefined;
    const dataUrl = canvas.toDataURL(mime, quality);
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = `seal_${Date.now()}.${format}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    if (navigator.share && navigator.canShare && navigator.canShare({ files: [] })) {
      canvas.toBlob(async (blob) => {
        if (blob) {
          try {
            const file = new File([blob], `seal_${Date.now()}.${format}`, { type: blob.type });
            await navigator.share({ files: [file], title: '字体图' });
          } catch (e) {}
        }
      }, mime, quality);
    }
  }

  // 把画布绘制结果拷贝到展示用 <img>（隐藏的 canvas 仅作离屏渲染）
  function updatePreviewImage() {
    const canvas = $('#seal-canvas');
    const img = $('#seal-img');
    if (!canvas || !img) return;
    if (!canvas.width || !canvas.height) { img.style.display = 'none'; img.removeAttribute('src'); return; }
    img.style.width = canvas.style.width;
    img.style.height = canvas.style.height;
    canvas.toBlob((blob) => {
      if (!blob) return;
      if (window._sealImgUrl) URL.revokeObjectURL(window._sealImgUrl);
      window._sealImgUrl = URL.createObjectURL(blob);
      img.src = window._sealImgUrl;
      img.style.display = 'block';
    }, 'image/png');
  }

  // ============================================================
  // 预览图交互：桌面滚轮缩放 / 移动端双指捏合缩放 + 单指拖动 / 单击选中 / 长按下载
  // ============================================================
  const view = { scale: 1, x: 0, y: 0 };
  const _ptrs = new Map();
  let _pinch = null;
  let _lpTimer = null, _lpFired = false;
  let _downX = 0, _downY = 0, _lastX = 0, _lastY = 0, _downT = 0, _moved = false, _downType = '';

  function _stage() { return $('#seal-stage'); }
  function clampScale(s) { return Math.max(1, Math.min(6, s)); }

  function applyView() {
    const st = _stage();
    if (!st) return;
    st.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.scale})`;
    st.style.touchAction = view.scale > 1 ? 'none' : 'pan-y';
  }
  function resetView() { view.scale = 1; view.x = 0; view.y = 0; applyView(); }

  // 以 (cx,cy) 屏幕坐标为锚点缩放，保持该点指向同一内部像素
  function zoomAt(cx, cy, factor) {
    const st = _stage();
    if (!st) return;
    const rect = st.getBoundingClientRect();
    const ns = clampScale(view.scale * factor);
    if (ns === view.scale) return;
    const ix = (cx - rect.left) / view.scale;
    const iy = (cy - rect.top) / view.scale;
    view.x = cx - rect.left - ix * ns;
    view.y = cy - rect.top - iy * ns;
    view.scale = ns;
    applyView();
  }

  function _dist(a, b) { return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY); }
  function _mid(a, b) { return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 }; }

  function triggerDownload() {
    const canvas = $('#seal-canvas');
    if (!canvas || !canvas.width) return;
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `seal_${Date.now()}.png`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    }, 'image/png');
  }

  function toggleSelect() {
    const st = _stage();
    if (!st) return;
    st.classList.toggle('selected');
    const bar = $('#action-bar');
    if (bar) bar.style.display = 'flex';
  }

  function onPointerDown(e) {
    const st = _stage();
    if (!st) return;
    _ptrs.set(e.pointerId, e);
    if (st.setPointerCapture) { try { st.setPointerCapture(e.pointerId); } catch (err) {} }

    if (_ptrs.size === 2) {                       // 进入双指捏合
      const [p1, p2] = [..._ptrs.values()];
      const rect = st.getBoundingClientRect();
      _pinch = {
        dist0: _dist(p1, p2),
        midX: _mid(p1, p2).x, midY: _mid(p1, p2).y,
        scale0: view.scale, x0: view.x, y0: view.y,
        rectL: rect.left, rectT: rect.top
      };
      if (_lpTimer) { clearTimeout(_lpTimer); _lpTimer = null; }
      return;
    }
    // 单指 / 单鼠标
    _downX = _lastX = e.clientX; _downY = _lastY = e.clientY;
    _downT = Date.now(); _moved = false; _downType = e.pointerType; _lpFired = false;
    if (e.pointerType === 'touch') {
      if (_lpTimer) clearTimeout(_lpTimer);
      _lpTimer = setTimeout(() => { _lpFired = true; triggerDownload(); }, 600);
    }
  }

  function onPointerMove(e) {
    if (!_ptrs.has(e.pointerId)) return;
    _ptrs.set(e.pointerId, e);
    const st = _stage();

    if (_ptrs.size === 2 && _pinch) {             // 双指捏合 + 平移
      const [p1, p2] = [..._ptrs.values()];
      const dist = _dist(p1, p2);
      const mid = _mid(p1, p2);
      const ns = clampScale(_pinch.scale0 * (_pinch.dist0 ? dist / _pinch.dist0 : 1));
      const ix = (_pinch.midX - _pinch.rectL) / _pinch.scale0;
      const iy = (_pinch.midY - _pinch.rectT) / _pinch.scale0;
      const layoutL = _pinch.rectL - _pinch.x0;   // transform-origin:0 0，布局左 = rect.left - translateX
      const layoutT = _pinch.rectT - _pinch.y0;
      view.scale = ns;
      view.x = mid.x - layoutL - ix * ns;
      view.y = mid.y - layoutT - iy * ns;
      st.classList.add('dragging');
      applyView();
      return;
    }
    if (_ptrs.size === 1) {
      if (Math.hypot(e.clientX - _downX, e.clientY - _downY) > 8) {
        _moved = true;
        if (_lpTimer) { clearTimeout(_lpTimer); _lpTimer = null; }
        if (view.scale > 1) {                     // 放大态下：单指拖动平移
          view.x += e.clientX - _lastX;
          view.y += e.clientY - _lastY;
          st.classList.add('dragging');
          applyView();
        }
      }
      _lastX = e.clientX; _lastY = e.clientY;
    }
  }

  function onPointerUp(e) {
    if (_lpTimer) { clearTimeout(_lpTimer); _lpTimer = null; }
    _ptrs.delete(e.pointerId);
    const st = _stage();
    if (st && st.releasePointerCapture) { try { st.releasePointerCapture(e.pointerId); } catch (err) {} }
    if (_ptrs.size < 2) _pinch = null;
    if (st) st.classList.remove('dragging');
    if (_ptrs.size === 0) {
      const dt = Date.now() - _downT;
      if (!_moved && !_lpFired && dt < 350) toggleSelect();   // 轻点/单击 = 选中
    }
  }

  function onWheel(e) {
    e.preventDefault();
    zoomAt(e.clientX, e.clientY, e.deltaY < 0 ? 1.12 : 1 / 1.12);
  }

  function setupPreviewInteractions() {
    const st = _stage();
    if (!st) return;
    st.addEventListener('pointerdown', onPointerDown);
    st.addEventListener('pointermove', onPointerMove);
    st.addEventListener('pointerup', onPointerUp);
    st.addEventListener('pointercancel', onPointerUp);
    st.addEventListener('wheel', onWheel, { passive: false });
    st.addEventListener('dblclick', (e) => {
      if (view.scale > 1.05) resetView();
      else zoomAt(e.clientX, e.clientY, 2.5 / view.scale);
    });
    resetView();
  }

  // ============================================================
  // 字体加载（fetch 分块 + FontFace 注入 + Cache API 本地持久化）
  // ============================================================
  // 字体请求统一追加版本号参数，绕过 CDN 对旧/残缺响应的缓存，发版即换新键
  function fontUrl(u) {
    let v = (document.getElementById('version-badge') || {}).textContent || '1.1.1';
    v = v.replace(/^v/i, '');   // badge 文本形如 "v1.0.13"，去掉前缀避免 ?v=v1.0.13
    const sep = u.indexOf('?') >= 0 ? '&' : '?';
    return u + sep + 'v=' + encodeURIComponent(v);
  }
  // 把 bytes/s 格式化为 KB/s、MB/s、B/s，用于下载速度显示
  function fmtSpeed(bps) {
    if (!bps || bps < 1) return '';
    if (bps >= 1024 * 1024) return (bps / 1048576).toFixed(2) + ' MB/s';
    if (bps >= 1024) return (bps / 1024).toFixed(1) + ' KB/s';
    return Math.round(bps) + ' B/s';
  }
  // 下载字体二进制：parallel<=1 时单连接；parallel>1 且服务器支持 Range 时分片并行下载（加速大字体）。
  // 字库以 .woff2 原样下发，下载后直接注入 FontFace，无需解压。

  async function fetchFontBinary(url, parallel, onProgress) {
    if (parallel > 1) {
      try { return await fetchFontBinaryParallel(url, parallel, onProgress); }
      catch (e) { console.warn('[Zhuantizi] 并行分片失败，回退单连接', e); }
    }
    const resp = await fetch(url, { cache: 'force-cache' });
    if (!resp.ok) throw new Error('HTTP ' + resp.status);
    const total = parseInt(resp.headers.get('content-length') || '0', 10);
    if (!resp.body || !resp.body.getReader) return await resp.blob();
    const reader = resp.body.getReader();
    const chunks = []; let loaded = 0;
    // 下载速度统计（EMA 平滑，每 ≥0.3s 刷新一次，避免抖动）
    const t0 = Date.now();
    let lastLoaded = 0, lastT = t0, speedBps = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value); loaded += value.length;
      const now = Date.now();
      const dt = (now - lastT) / 1000;
      if (dt >= 0.3) {
        const inst = (loaded - lastLoaded) / dt;
        speedBps = speedBps ? speedBps * 0.5 + inst * 0.5 : inst;
        lastLoaded = loaded; lastT = now;
      }
      const pct = total > 0 ? Math.min(100, Math.floor(loaded / total * 100)) : 0;
      if (onProgress) onProgress(pct, speedBps);
    }
    if (onProgress) onProgress(100, speedBps);
    return new Blob(chunks);
  }

  // 并行分片下载：仅在服务器支持 HTTP/2 且确认能提速时启用。
  // 当前线上为 nginx + HTTP/1.1，且出口带宽受限，并行多连接无法突破带宽瓶颈，
  // 反而因多连接握手 / 按 IP 限流开销更易拖慢，故默认关闭（parallel:1 走单连接）。
  async function fetchFontBinaryParallel(url, n, onProgress) {
    const head = await fetch(url, { method: 'HEAD', cache: 'force-cache' });
    const total = parseInt(head.headers.get('content-length') || '0', 10);
    const acceptRanges = (head.headers.get('accept-ranges') || '').toLowerCase().includes('bytes');
    if (!total || !acceptRanges) throw new Error('server-not-support-range');
    const size = Math.ceil(total / n);
    const parts = new Array(n);
    let received = 0;
    const t0 = Date.now();
    let lastRecv = 0, lastT = t0, speedBps = 0;
    await Promise.all(Array.from({ length: n }, async (_, i) => {
      const start = i * size;
      const end = Math.min(total - 1, start + size - 1);
      const resp = await fetch(url, { headers: { Range: `bytes=${start}-${end}` }, cache: 'force-cache' });
      if (!resp.ok && resp.status !== 206) throw new Error('HTTP ' + resp.status);
      parts[i] = await resp.arrayBuffer();
      received += parts[i].byteLength;
      const now = Date.now();
      const dt = (now - lastT) / 1000;
      if (dt >= 0.3) {
        const inst = (received - lastRecv) / dt;
        speedBps = speedBps ? speedBps * 0.5 + inst * 0.5 : inst;
        lastRecv = received; lastT = now;
      }
      if (onProgress) onProgress(Math.min(100, Math.floor(received / total * 100)), speedBps);
    }));
    if (onProgress) onProgress(100, speedBps);
    const totalLen = parts.reduce((a, b) => a + b.byteLength, 0);
    const merged = new Uint8Array(totalLen);
    let off = 0;
    for (const p of parts) { merged.set(new Uint8Array(p), off); off += p.byteLength; }
    return new Blob([merged], { type: 'font/woff2' });
  }

  async function loadFontWithProgress(name, url, onProgress, opts) {
    opts = opts || {};
    const parallel = opts.parallel > 1 ? opts.parallel : 1;
    const prog = (p, sp) => { if (onProgress) onProgress(p, name, false, sp); };
    try {
      let blob = null, fromCache = false;
      if (window.caches) {
        try {
          const cache = await caches.open('zhuantizi-fonts-v3');
          const hit = await cache.match(url);
          if (hit) { blob = await hit.blob(); fromCache = true; }
        } catch (e) {}
      }
      if (!blob) {
        blob = await fetchFontBinary(url, parallel, prog);
        if (window.caches) {
          try {
            const cache = await caches.open('zhuantizi-fonts-v3');
            await cache.put(url, new Response(blob));
          } catch (e) {}
        }
      } else {
        onProgress(100, name, true);
      }
      const blobUrl = URL.createObjectURL(blob);
      const ff = new FontFace(name, `url(${blobUrl})`);
      await ff.load();
      document.fonts.add(ff);
      onProgress(100, name, fromCache);
      return { ok: true, fromCache };
    } catch (e) {
      console.warn('[Zhuantizi] 字体加载失败:', name, e);
      onProgress(100, name, false);
      return { ok: false, fromCache: false };
    }
  }

  // 懒加载字体：页面打开一次性按指定顺序加载全部风格的「低分辨率常用字」档（高清全集推迟到点击按钮时按需加载）
  let fontsLoadingStarted = false;
  function ensureStyleFonts() {
    if (fontsLoadingStarted) return;
    fontsLoadingStarted = true;
    loadAllStyleFonts();
  }
  // 低分常用字库加载顺序：篆体 → 草书 → 金文 → 甲骨文（两级架构：常用字档 + 高清全集档，无补齐档）
  const MINI_ORDER = ['zhuan', 'cao', 'jin', 'jia'];
  async function loadAllStyleFonts() {
    for (const id of MINI_ORDER) {
      const st = STYLES[id], s = styleState[id];
      if (s.fontsStarted) continue;
      s.fontsStarted = true;
      await loadFontWithProgress(st.families.mini, fontUrl(st.urls.mini), (p, name, fromCache, sp) => { s.miniPct = p; s.miniSpeed = sp; if (!s.miniReady) updateHint(id); }, { parallel: 1 })
        .then((res) => {
          if (res && res.ok) { s.miniReady = true; tryLive(id); }
          else { s.miniFailed = true; updateHint(id); }
        })
        .catch(() => { s.miniFailed = true; updateHint(id); });
    }
  }

  // 按需加载高清全集字库（点击“生成高清图”时触发），返回 Promise，且对同一风格去重
  function ensureFullFont(id) {
    const st = STYLES[id], s = styleState[id];
    if (s.fullReady) return Promise.resolve(true);
    if (s.fullLoading) return s.fullLoading;
    s.fullLoading = (async () => {
      await loadFontWithProgress(st.families.full, fontUrl(st.urls.full), (p, name, fromCache, sp) => {
        s.fullPct = p; s.fullSpeed = sp;
        updateHiResModal(p, st.label, sp, fromCache);
      }, { parallel: 1 });   // 单连接：HTTP/1.1 + 带宽受限下，并行多连接反而更慢
      s.fullReady = true;
      s.fullLoading = null;
      return true;
    })();
    return s.fullLoading;
  }

  // 高清字库加载弹窗控制
  function openHiResModal(id) {
    const m = $('#hires-modal');
    if (!m) return;
    m.style.display = 'flex';
    const sub = $('#hires-sub');
    if (sub) sub.textContent = `首次生成高清${STYLES[id] ? STYLES[id].label : ''}图需下载完整字库，请稍候…`;
    const fill = $('#hires-fill'); if (fill) fill.style.width = '0%';
    const pct = $('#hires-pct'); if (pct) pct.textContent = '0%';
    const sp = $('#hires-speed'); if (sp) sp.textContent = '';
  }
  function updateHiResModal(pctVal, label, speedBps, fromCache) {
    const fill = $('#hires-fill'); if (fill) fill.style.width = (pctVal | 0) + '%';
    const p = $('#hires-pct'); if (p) p.textContent = (pctVal | 0) + '%';
    const sp = $('#hires-speed');
    if (sp) {
      if (fromCache) sp.textContent = '（已缓存，秒开）';
      else if (speedBps) sp.textContent = '↓ ' + fmtSpeed(speedBps);
      else sp.textContent = '';
    }
  }
  function closeHiResModal() {
    const m = $('#hires-modal'); if (m) m.style.display = 'none';
  }

  function tryLive(id) {
    const st = STYLES[id], s = styleState[id];
    if (s.liveRendered) return;
    const ready = s.miniReady;          // 四种风格均先加载低分常用字档，miniReady 即首屏可绘
    if (!ready || !s.dataReady) return;
    s.liveRendered = true;
    generateSealImage(true, false);
  }

  // ============================================================
  // 风格切换
  // ============================================================
  function switchStyle(id) {
    if (!STYLES[id]) return;
    currentStyle = id;
    try { localStorage.setItem(LS_STYLE, id); } catch (e) {}
    // 更新下拉与页脚
    const sel = $('#style-select');
    if (sel && sel.value !== id) sel.value = id;
    const credit = $('#credit-text');
    if (credit) credit.innerHTML = STYLES[id].credit;
    // 清空画布与提示，等该风格字体就绪
    const canvas = $('#seal-canvas');
    if (canvas) { canvas.width = 0; canvas.height = 0; }
    const hint = $('#gen-hint');
    if (hint) { hint.style.display = 'block'; hint.textContent = `${STYLES[id].label}字体加载中…`; }
    const legend = $('#seal-legend'); if (legend) legend.style.display = 'none';
    // 触发字体加载（全局一次性，按 篆体→草书→金文→甲骨文 顺序）并渲染
    ensureStyleFonts();
    generateSealImage(true, false);
  }

  // ============================================================
  // EVENT BINDINGS
  // ============================================================
  function bindEvents() {
    $('#btn-generate').addEventListener('click', async () => {
      const id = currentStyle;
      const s = styleState[id];
      if (!s || !s.fullReady) {
        openHiResModal(id);
        try { await ensureFullFont(id); } catch (e) {}
        closeHiResModal();
      }
      generateSealImage(false, true);
    });
    const cancelBtn = $('#hires-cancel');
    if (cancelBtn) cancelBtn.addEventListener('click', () => closeHiResModal());
    $('#btn-save-jpg').addEventListener('click', () => saveCanvas($('#seal-canvas'), 'jpg'));
    $('#btn-save-png').addEventListener('click', () => saveCanvas($('#seal-canvas'), 'png'));

    const saveInput = () => { try { localStorage.setItem(LS_KEY, $('#input-text').value); } catch (e) {} };

    let genTimer = null;
    let composing = false;
    const scheduleGen = () => { clearTimeout(genTimer); genTimer = setTimeout(() => generateSealImage(true, false), 300); };
    $('#input-text').addEventListener('compositionstart', () => { composing = true; });
    $('#input-text').addEventListener('compositionend', () => { composing = false; saveInput(); scheduleGen(); });
    $('#input-text').addEventListener('input', (e) => {
      if (composing || (e && e.isComposing) || (e && e.keyCode === 229)) return;
      saveInput(); scheduleGen();
    });
    ['chars-per-col', 'cell-size', 'fg-color', 'bg-color'].forEach(id => {
      $('#' + id).addEventListener('input', () => generateSealImage(true, false));
    });

    const sel = $('#style-select');
    if (sel) sel.addEventListener('change', () => switchStyle(sel.value));
  }

  // ============================================================
  // BOOT
  // ============================================================
  async function init() {
    bindEvents();
    setupPreviewInteractions();

    // 恢复上次输入与风格
    try {
      const saved = localStorage.getItem(LS_KEY);
      if (saved) $('#input-text').value = saved.slice(0, 5000);
      else $('#input-text').value = '天人合一';   // 默认文字
    } catch (e) {
      $('#input-text').value = '天人合一';
    }
    try {
      const savedStyle = localStorage.getItem(LS_STYLE);
      if (savedStyle && STYLES[savedStyle]) currentStyle = savedStyle;
    } catch (e) {}

    // 下拉与页脚初始值
    const sel = $('#style-select');
    if (sel) sel.value = currentStyle;
    const credit = $('#credit-text');
    if (credit) credit.innerHTML = STYLES[currentStyle].credit;

    const hint = $('#gen-hint');
    hint.style.display = 'block';
    hint.textContent = '字库数据加载中…';

    // ① 加载全部风格元数据（小 JSON，并行）
    await loadAllData();
    await preloadSealImages();

    // ② 一次性加载全部风格的「低分辨率常用字」档（顺序：篆体→草书→金文→甲骨文），就绪后自动实时预览 / 高清重绘
    ensureStyleFonts();

    // 极端兜底：30s 后仍强制渲染（仅当该风格字库真正加载成功时才出图；否则提示失败，避免回退成其它字体）
    setTimeout(() => {
      const fb = styleState[currentStyle];
      if (fb && !fb.liveRendered) {
        fb.liveRendered = true;
        fb.dataReady = true;
        const fam = STYLES[currentStyle].families.mini;
        if (fb.miniReady || document.fonts.check('1em "' + fam + '"')) {
          fb.miniReady = true;
          generateSealImage(true, false);
        } else {
          fb.miniFailed = true;
          const h = $('#gen-hint');
          if (h) { h.style.display = 'block'; h.textContent = `${STYLES[currentStyle].label}字体加载超时，请检查网络后刷新`; }
        }
      }
    }, 30000);

    console.log('[Zhuantizi] init done. currentStyle =', currentStyle);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
