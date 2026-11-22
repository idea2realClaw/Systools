// 用 playwright 打开 ffmpegtool 视频号解析器，拿到明文 MP4 直链
// 用法: node sph_resolve.js "https://weixin.qq.com/sph/xxxx"
const { chromium } = require('C:/Users/zhuxi/WorkBuddy/Claw/node_modules/playwright');
const fs = require('fs');

const url = process.argv[2] || 'https://weixin.qq.com/sph/AH55j3dto9';
const OUT = process.argv[3] || 'resolve_out.json';

(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({
    userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    viewport: { width: 1440, height: 1000 },
    permissions: ['clipboard-read', 'clipboard-write'],
  });
  const page = await ctx.newPage();
  await page.goto('https://ffmpegtool.com/parse/wechat-channels', { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(2000);

  // 1) 填分享链接
  await page.locator('textarea').first().fill(url);
  await page.waitForTimeout(300);

  // 2) 点"开始解析"
  const parseBtn = page.locator('button:has-text("开始解析")').first();
  if (await parseBtn.count()) await parseBtn.click();
  else throw new Error('未找到"开始解析"按钮，页面可能改版');

  // 3) 等"复制链接"出现（最多 40s）
  await page.locator('button:has-text("复制链接")').first().waitFor({ state: 'visible', timeout: 40000 }).catch(() => {});
  await page.waitForTimeout(2000);

  // 4) 点"复制链接"并从剪贴板读直链
  let direct = '';
  const copyBtns = page.locator('button:has-text("复制链接")');
  const n = await copyBtns.count();
  for (let i = 0; i < n; i++) {
    try {
      await copyBtns.nth(i).click();
      await page.waitForTimeout(400);
      const t = await page.evaluate(() => navigator.clipboard.readText());
      if (t && t.startsWith('http') && (t.includes('stodownload') || t.includes('.mp4'))) { direct = t; break; }
    } catch (e) {}
  }

  if (!direct) {
    // 兜底：从 video currentSrc（blob 不行）或页面文本里找直链
    const vids = await page.evaluate(() => Array.from(document.querySelectorAll('video')).map(v => v.src).filter(s => s && s.startsWith('http')));
    direct = vids[0] || '';
  }

  const dump = { inputUrl: url, directUrl: direct, ok: !!direct };
  fs.writeFileSync(OUT, JSON.stringify(dump, null, 2));
  if (direct) console.log(direct);
  else { console.error('解析失败，未拿到直链。页面文本：', (await page.locator('body').innerText()).slice(0, 800)); process.exitCode = 2; }
  await browser.close();
})().catch(e => { console.error('FATAL', e); process.exit(1); });
