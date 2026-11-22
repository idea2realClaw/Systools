# 提示词模板与示例

## 结构公式

> **主体** + **场景/光线** + **镜头与景别** + **材质质感** + **风格参照** + **用途与留白**

同一张免费额度，按这六段写出片率明显更高。FLUX.1 schnell 对英文遵循更稳，
中文提示词容易丢细节；需要中文意境时，建议把意境翻成具体的视觉描述再写。

## 模板

```
{主体及动作或状态}, {场景与光线}, {镜头焦段/景别/机位}, {材质与细节质感},
{摄影或绘画风格参照}, {色调}, {用途与留白要求}
```

## 可直接用的示例

| 用途 | 提示词 |
|---|---|
| 商业静物 | `A celadon tea cup resting on coarse linen cloth, early morning side backlight, thin steam rising from the rim, 50mm lens shallow depth of field, commercial still-life photography, warm gray tones, clean negative space on the right` |
| 产品海报 | `Minimalist product shot of a matte black ceramic vase on a pale stone plinth, soft north-facing window light, subtle shadow gradient, 85mm lens, editorial photography, muted beige palette, space for a headline in the upper left` |
| 自然风光 | `Wide landscape of misty bamboo forest at dawn, layered depth, thin fog between stalks, soft diffused light, 35mm lens, fine-art nature photography, desaturated green palette, calm composition` |
| 报告配图 | `Clean isometric illustration of a data pipeline, nodes connected by thin lines, soft blue and warm gray palette, flat vector style, white background, generous empty margins for annotation` |
| 人物肖像 | `Portrait of an elderly craftsman in a sunlit workshop, warm rim light on the face, 85mm lens shallow depth of field, documentary photography, natural skin texture, muted amber palette` |

## 省额度的迭代法

1. 先用 `--steps 4` 出小批构图候选（默认就是 4，也是性价比最高档）。
2. 选定构图后，把不满意的点用"把 X 改成 Y"式描述追加到 prompt 迭代，而不是整张重抽。
3. 需要更精细时才把 `steps` 提到 8；每张成本随 steps 线性上涨（9.60 neurons/step）。
4. 需要特定尺寸用 `--resize WxH --resize-mode crop|contain` 本地处理，不消耗额外额度。
5. 批量前先 `--dry-run` 看请求体和 neuron 估算，避免一整队打错字段被 400。

## 批量文件格式

`jobs.jsonl` 每行一个 JSON 对象，**只允许 `prompt` 和可选 `steps`**：

```json
{"prompt": "...", "steps": 4}
{"prompt": "...", "steps": 8}
```

其它字段会被合并进请求体；REST schema 是 `additionalProperties: false`，
多一个字段就会 400。也支持纯文本一行一个 prompt（此时统一用 CLI 的 `--steps`）。
