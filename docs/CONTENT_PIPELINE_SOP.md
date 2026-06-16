# Oner Command - 内容创作工作流 SOP

> 视频制作 + 文案生成的标准操作流程与 Prompt 模板库

---

## 一、工作流总览

```
用户输入 → PM Agent 解析 → Content Pipeline Agent 执行
    ↓
    1. 选题分析（Ollama Qwen3-8B）
    2. 脚本生成（Ollama Qwen3-8B）
    3. 视频渲染（ComfyUI Wan2.1）+ 封面生成（SD WebUI）[并行]
    4. 文案优化（Ollama Qwen3-8B）
    5. 内容打包
    ↓
输出：视频 + 封面 + 文案 + 标签 → 待发布
```

---

## 二、触发方式

### 2.1 Widget 对话触发（推荐）

在 Oner Command Widget 中直接输入自然语言：

| 说法 | 触发的任务类型 | 执行链路 |
|------|--------------|---------|
| "帮我做一个关于 AI 编程工具的抖音短视频" | `create_video` | 全链路 |
| "帮我写一个智能家居测评的脚本" | `generate_script` | 选题 → 脚本 |
| "帮我写一个健身打卡的小红书文案" | `generate_caption` | LLM 直接生成 |
| "今天热点做个视频" | `trending_to_video` | 热点 → 全链路 |
| "从 ProductHunt RSS 生成一期视频" | `rss_to_content` | RSS → 脚本 |
| "制作并发布到抖音" | `full_publish` | 全链路 + 发布 |

### 2.2 PM Agent API 触发

```bash
curl -X POST http://100.64.0.1:8080/task/create \
  -H "Content-Type: application/json" \
  -d '{
    "type": "create_video",
    "prompt": "做一个关于 Claude Code 的测评视频",
    "params": {
      "platform": "douyin",
      "content_type": "short_video",
      "render_video": true,
      "generate_thumbnail": true,
      "keywords": ["Claude Code", "AI编程", "效率工具"]
    }
  }'
```

---

## 三、各环节 SOP

### 3.1 选题分析

**输入**：用户提供的选题标题 + 描述 + 目标平台
**执行者**：Ollama Qwen3-8B（Win 笔记本 :11434 或 Mac Mini :11434）
**输出**：ContentBrief（角度、受众、风格、钩子策略）

#### Prompt 模板

```
你是一个短视频选题分析师。根据以下信息，分析并生成内容创作简报。

输入信息：
- 选题标题：{title}
- 描述：{description}
- 目标平台：{platform}
- 关键词：{keywords}

输出 JSON 格式：
{
  "angle": "切入角度描述",
  "target_audience": "目标受众画像",
  "estimated_duration_sec": 60,
  "style": "informative|entertaining|tutorial|review",
  "hook_strategy": "开头钩子策略描述"
}
```

#### 平台适配规则

| 平台 | 建议时长 | 风格偏好 | 钩子策略 |
|------|:-------:|---------|---------|
| 抖音 | 30-60s | 节奏快、信息密度高 | 前3秒抛出冲突/反常识/数字 |
| 小红书 | 45-90s | 真实感、种草向 | "我用了XX天，发现..." |
| B站 | 3-10min | 深度、有梗、有态度 | "今天聊一个XX的事" |
| 微信视频号 | 30-60s | 实用、生活化 | "很多人不知道..." |

---

### 3.2 脚本生成

**输入**：ContentBrief
**执行者**：Ollama Qwen3-8B
**输出**：ScriptOutput（钩子 + 分段口播 + 画面描述 + CTA + 标签 + 文案）

#### Prompt 模板

```
你是一个专业的短视频脚本创作者。根据以下简报生成完整的视频脚本。

内容简报：
- 选题：{title}
- 切入角度：{angle}
- 目标受众：{audience}
- 时长：{duration}秒
- 风格：{style}
- 钩子策略：{hook_strategy}
- 平台：{platform}

输出 JSON 格式：
{
  "title": "视频标题",
  "hook": "开头3秒钩子文案（要抓眼球）",
  "body_sections": [
    {
      "section_title": "段落标题",
      "narration": "口播文案（每段15-20秒）",
      "visual_desc": "画面描述（用于AI视频生成或剪辑参考）",
      "duration_sec": 15
    }
  ],
  "cta": "结尾引导文案",
  "total_duration_sec": 60,
  "hashtags": ["标签1", "标签2", "标签3"],
  "caption": "平台发布文案（含emoji，适合{platform}）"
}

要求：
1. hook 必须在前3秒抓住注意力
2. 每段口播文案口语化、有节奏感
3. visual_desc 描述要具体，便于AI视频生成
4. caption 要符合{platform}平台调性
5. hashtags 选择热门且相关的标签
```

#### 脚本质量检查清单

- [ ] 钩子是否有冲击力（反常识/数字/冲突/提问）
- [ ] 每段口播是否在 15-20 秒内（约 40-60 字）
- [ ] 画面描述是否具体（场景/人物/动作/色调）
- [ ] CTA 是否有明确引导（关注/评论/点赞/分享）
- [ ] 标签是否包含热门标签 + 精准标签 + 品牌标签

---

### 3.3 视频渲染

**输入**：ScriptOutput 的 visual_desc
**执行者**：ComfyUI + Wan2.1-1.3B（Win 笔记本 :8188）
**输出**：MP4 视频文件

#### ComfyUI 工作流配置

```json
{
  "workflow": "wan2.1_text2video.json",
  "params": {
    "width": 1280,
    "height": 720,
    "fps": 24,
    "steps": 30,
    "cfg_scale": 7.5
  }
}
```

#### 画面描述转 ComfyUI Prompt 技巧

| 脚本中的 visual_desc | 转换后的 ComfyUI Prompt |
|---------------------|------------------------|
| "一个人在电脑前写代码" | `A person coding on a laptop, close-up shot, warm lighting, modern office, cinematic, 4k` |
| "手机屏幕展示 App 界面" | `Smartphone screen showing app interface, clean UI design, product showcase, bright lighting` |
| "户外街景，快节奏切换" | `Urban street scene, fast-paced montage, dynamic camera movement, city life, vibrant colors` |

#### 渲染参数建议

| 内容类型 | 分辨率 | 帧率 | 时长 | steps | CFG |
|---------|:-----:|:----:|:----:|:-----:|:---:|
| 抖音竖屏 | 720x1280 | 24 | 30-60s | 25 | 7.5 |
| B站横屏 | 1920x1080 | 24 | 3-10min | 30 | 7.5 |
| 小红书图文 | 1080x1440 | 24 | 45-90s | 25 | 7.0 |
| 封面图 | 1280x720 | — | — | 20 | 7.0 |

---

### 3.4 封面生成

**输入**：脚本标题 + 钩子文案
**执行者**：SD WebUI（Win 笔记本 :7860）
**输出**：PNG 封面图

#### Prompt 模板

```
professional thumbnail for video: {title}, {hook}, clean layout, bold text area, eye-catching colors, 16:9 aspect ratio, high quality
```

#### 封面设计原则

- **3 秒原则**：封面要在 3 秒内传达视频主题
- **对比色**：使用高对比配色吸引眼球
- **文字区域**：预留标题文字空间（左上或居中）
- **人脸/物体**：有明确主体比纯文字更吸引点击

---

### 3.5 文案优化

**输入**：脚本中的 caption + 平台信息
**执行者**：Ollama Qwen3-8B
**输出**：平台优化后的发布文案

#### Prompt 模板

```
优化以下平台发布文案，使其更符合{platform}的调性和算法偏好。

原始文案：{caption}
视频标题：{title}
标签：{hashtags}

要求：
1. 前20字必须有吸引力（{platform}算法权重）
2. 适当使用emoji但不过度
3. 加入1-2个互动引导（提问/投票/评论区见）
4. 字数控制在{platform}建议范围内

输出优化后的文案。
```

#### 各平台文案规范

| 平台 | 标题字数 | 正文建议 | emoji | 标签数量 | 互动引导 |
|------|:-------:|---------|:-----:|:-------:|---------|
| 抖音 | 15-30字 | 50-200字 | 适量 | 3-5个 | "评论区告诉我" |
| 小红书 | 10-20字 | 100-500字 | 多用 | 5-10个 | "收藏备用/评论区交流" |
| B站 | 20-50字 | 200-1000字 | 少用 | 3-5个 | "一键三连/弹幕见" |
| 微信 | 15-30字 | 50-200字 | 少用 | 2-3个 | "点赞/在看" |

---

## 四、完整示例

### 输入

> "帮我做一个关于 Claude Code AI 编程助手的抖音短视频"

### 执行过程

**Step 1 — 选题分析**

```json
{
  "angle": "从程序员视角体验 Claude Code，对比传统编程效率提升",
  "target_audience": "25-35岁程序员、技术爱好者、效率工具控",
  "estimated_duration_sec": 60,
  "style": "tutorial",
  "hook_strategy": "用具体数字对比：以前2小时的任务现在5分钟"
}
```

**Step 2 — 脚本生成**

```json
{
  "title": "我用AI写代码，2小时的任务只用了5分钟",
  "hook": "一个2小时的Bug修复，我只用了5分钟。不是因为我变强了，是因为我换了个搭档。",
  "body_sections": [
    {
      "section_title": "痛点引入",
      "narration": "你有没有遇到过这种Bug，看代码看了半小时，改了一行，结果又冒出三个新Bug？",
      "visual_desc": "程序员面对满屏代码抓狂的特写，快速切换不同报错画面",
      "duration_sec": 15
    },
    {
      "section_title": "工具介绍",
      "narration": "Claude Code 是 Anthropic 出的AI编程助手，直接在终端里用，它能理解你的整个项目。",
      "visual_desc": "终端界面展示 Claude Code 对话过程，代码自动补全和修改的实时画面",
      "duration_sec": 20
    },
    {
      "section_title": "实操演示",
      "narration": "看好了，我只说了一句话：帮我修复这个登录页面的表单验证Bug。它自己读了代码，找到了问题，改了三个文件，还帮我跑了测试。",
      "visual_desc": "分屏展示：左侧终端输入指令，右侧代码文件实时变化，测试全部通过",
      "duration_sec": 20
    },
    {
      "section_title": "总结引导",
      "narration": "这不是替代你，而是让你从搬砖变成指挥。想试试的评论区扣1，我整理了一份入门指南。",
      "visual_desc": "对比画面：左边传统编程（手动搬砖），右边AI辅助（指挥官视角）",
      "duration_sec": 10
    }
  ],
  "cta": "评论区扣1，送你Claude Code入门指南",
  "total_duration_sec": 65,
  "hashtags": ["ClaudeCode", "AI编程", "程序员日常", "效率工具", "Anthropic"],
  "caption": "🔥 一个2小时的Bug修复，我只用了5分钟\n\n不是因为我变强了，而是因为我换了个搭档 —— Claude Code\n\n直接在终端里用的AI编程助手，能理解你的整个项目上下文\n\n✅ 自动读代码 ✅ 定位Bug ✅ 修改文件 ✅ 跑测试\n\n这不是替代你，而是让你从搬砖变成指挥 🎯\n\n💬 评论区扣1，送你入门指南\n\n#ClaudeCode #AI编程 #程序员日常 #效率工具 #Anthropic"
}
```

**Step 3 — 视频渲染 + 封面生成（并行）**

- ComfyUI 渲染 4 段视频片段
- SD WebUI 生成封面图

**Step 4 — 文案优化**

输出符合抖音调性的最终发布文案（已包含在上方 caption 中）。

**Step 5 — 打包输出**

```json
{
  "title": "我用AI写代码，2小时的任务只用了5分钟",
  "caption": "🔥 一个2小时的Bug修复...",
  "hashtags": ["ClaudeCode", "AI编程", "程序员日常", "效率工具", "Anthropic"],
  "video_path": "/data/videos/claude_code_review_20260615.mp4",
  "thumbnail_path": "/data/thumbnails/claude_code_review_20260615.png",
  "target_platforms": ["douyin"],
  "status": "ready"
}
```

---

## 五、定时内容生产

通过 PM Agent 调度，可实现定时内容生产：

```
每天早上 8:00 → Crawler Agent 抓取 RSSHub 热点
    → Content Pipeline Agent 分析热点
    → 生成 3 个候选选题
    → 推送到 Widget 等待确认
    → 用户确认后自动执行全链路
```

### 配置方式（Widget 对话）

> "每天早上帮我看看 ProductHunt 和 GitHub Trending，选出 3 个适合做视频的选题"

PM Agent 会自动创建定时任务，调度 Crawler + Content Pipeline 协作。

---

## 六、设备分工

| 环节 | 执行设备 | 服务 | 端口 |
|------|---------|------|:----:|
| 选题分析 | Mac Mini / Win 笔记本 | Ollama Qwen3-8B | :11434 |
| 脚本生成 | Mac Mini / Win 笔记本 | Ollama Qwen3-8B | :11434 |
| 视频渲染 | Win 笔记本 | ComfyUI + Wan2.1 | :8188 |
| 封面生成 | Win 笔记本 | SD WebUI | :7860 |
| 文案优化 | Mac Mini / Win 笔记本 | Ollama Qwen3-8B | :11434 |
| 后期剪辑 | Mac Mini | 剪映专业版 | — |
| 素材存储 | 台式机 / NAS | 本地存储 + MinIO | :9000 |
| 代码仓库 | NAS | GitLab | :2222 |

---

## 七、扩展计划

- **Phase 2**：接入剪映 API 实现自动剪辑（字幕、转场、BGM）
- **Phase 2**：接入各平台 API 实现自动发布（抖音开放平台、小红书创作者中心）
- **Phase 3**：基于历史数据训练个性化文案风格模型
- **Phase 3**：A/B 测试不同钩子策略，自动优化转化率
