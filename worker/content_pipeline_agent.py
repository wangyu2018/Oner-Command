"""
Oner Command - Content Pipeline Agent (内容创作流水线 Agent)
端到端串联：选题 → 文案生成 → 视频脚本 → 视频渲染 → 配图生成 → 后期指令 → 分发

部署建议：Mac Mini 或 Win 笔记本均可，推荐 Mac Mini（有剪映）
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional

import httpx
from pydantic import BaseModel, Field

from .agent import WorkerAgent, WorkerConfig

logger = logging.getLogger(__name__)


# ============================================================
# 数据模型
# ============================================================

class ContentTopic(BaseModel):
    """选题"""
    source: str = ""              # "manual" | "trending" | "rss" | "schedule"
    title: str = ""
    description: str = ""
    target_platform: str = "douyin"  # douyin | xiaohongshu | bilibili | wechat
    content_type: str = "short_video"  # short_video | article | thread
    keywords: List[str] = Field(default_factory=list)
    reference_urls: List[str] = Field(default_factory=list)


class ContentBrief(BaseModel):
    """内容简报（NLU 输出）"""
    topic: ContentTopic
    angle: str = ""               # 切入角度
    target_audience: str = ""     # 目标受众
    estimated_duration_sec: int = 60
    style: str = "informative"     # informative | entertaining | tutorial | review
    hook_strategy: str = ""       # 开头钩子策略


class ScriptOutput(BaseModel):
    """视频脚本输出"""
    title: str = ""
    hook: str = ""                # 开头 3 秒钩子
    body_sections: List[dict] = Field(default_factory=list)  # [{section_title, narration, visual_desc, duration_sec}]
    cta: str = ""                 # 结尾引导
    total_duration_sec: int = 60
    hashtags: List[str] = Field(default_factory=list)
    caption: str = ""             # 平台文案


class VideoRenderResult(BaseModel):
    """视频渲染结果"""
    success: bool
    video_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    duration_sec: int = 0
    error: Optional[str] = None


class ContentPackage(BaseModel):
    """最终内容包（待分发）"""
    title: str
    caption: str
    hashtags: List[str]
    video_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    article_markdown: Optional[str] = None
    target_platforms: List[str]
    scheduled_at: Optional[str] = None
    status: str = "ready"  # ready | published | failed


# ============================================================
# Prompt 模板
# ============================================================

TOPIC_ANALYSIS_PROMPT = """你是一个短视频选题分析师。根据以下信息，分析并生成内容创作简报。

输入信息：
- 选题标题：{title}
- 描述：{description}
- 目标平台：{platform}
- 关键词：{keywords}

输出 JSON 格式：
{{
  "angle": "切入角度描述",
  "target_audience": "目标受众画像",
  "estimated_duration_sec": 60,
  "style": "informative|entertaining|tutorial|review",
  "hook_strategy": "开头钩子策略描述"
}}
"""

SCRIPT_GENERATION_PROMPT = """你是一个专业的短视频脚本创作者。根据以下简报生成完整的视频脚本。

内容简报：
- 选题：{title}
- 切入角度：{angle}
- 目标受众：{audience}
- 时长：{duration}秒
- 风格：{style}
- 钩子策略：{hook_strategy}
- 平台：{platform}

输出 JSON 格式：
{{
  "title": "视频标题",
  "hook": "开头3秒钩子文案（要抓眼球）",
  "body_sections": [
    {{
      "section_title": "段落标题",
      "narration": "口播文案（每段15-20秒）",
      "visual_desc": "画面描述（用于AI视频生成或剪辑参考）",
      "duration_sec": 15
    }}
  ],
  "cta": "结尾引导文案",
  "total_duration_sec": 60,
  "hashtags": ["标签1", "标签2", "标签3"],
  "caption": "平台发布文案（含emoji，适合{platform}）"
}}

要求：
1. hook 必须在前3秒抓住注意力
2. 每段口播文案口语化、有节奏感
3. visual_desc 描述要具体，便于AI视频生成
4. caption 要符合{platform}平台调性
5. hashtags 选择热门且相关的标签
"""

CAPTION_REFINE_PROMPT = """优化以下平台发布文案，使其更符合{platform}的调性和算法偏好。

原始文案：{caption}
视频标题：{title}
标签：{hashtags}

要求：
1. 前20字必须有吸引力（{platform}算法权重）
2. 适当使用emoji但不过度
3. 加入1-2个互动引导（提问/投票/评论区见）
4. 字数控制在{platform}建议范围内

输出优化后的文案。"""


class ContentPipelineAgent(WorkerAgent):
    """
    Content Pipeline Agent - 内容创作流水线

    完整链路：
    1. 选题分析 → 2. 脚本生成 → 3. 视频渲染 → 4. 配图生成 → 5. 文案优化 → 6. 打包分发

    可通过 PM Agent 一句话触发：
    "帮我做一个关于 XXX 的抖音短视频"
    "今天的热点话题生成一个小红书图文"
    "根据这个 RSS 生成一期 B站视频"
    """

    def __init__(self, config: WorkerConfig):
        if not config.capabilities:
            config.capabilities = [
                "content_creation", "script_writing", "video_gen",
                "image_gen", "copywriting", "publishing",
            ]
        super().__init__(config)

        # 服务地址（可通过环境变量覆盖）
        self.ollama_url = "http://localhost:11434"
        self.comfyui_url = "http://localhost:8188"
        self.sd_url = "http://localhost:7860"
        self.rsshub_url = "http://100.64.0.1:1200"

    async def execute_task(self, task_data: dict) -> dict:
        task_type = task_data.get("type", "")
        prompt = task_data.get("prompt", "")
        params = task_data.get("params", {})

        if task_type == "create_video":
            return await self._full_pipeline(prompt, params)
        elif task_type == "generate_script":
            return await self._generate_script_only(prompt, params)
        elif task_type == "render_video":
            return await self._render_video_only(prompt, params)
        elif task_type == "generate_caption":
            return await self._generate_caption_only(prompt, params)
        elif task_type == "trending_to_video":
            return await self._trending_to_video(params)
        elif task_type == "rss_to_content":
            return await self._rss_to_content(params)
        elif task_type == "full_publish":
            return await self._full_publish(prompt, params)
        else:
            return {"success": False, "error": f"Unknown task type: {task_type}"}

    # ============================================================
    # 完整流水线
    # ============================================================

    async def _full_pipeline(self, prompt: str, params: dict) -> dict:
        """
        完整内容创作流水线：
        选题 → 文案 → 脚本 → 视频 → 配图 → 打包
        """
        results = {}

        # Step 1: 选题分析
        logger.info(f"[Pipeline] Step 1: 选题分析 - {prompt[:50]}")
        topic = ContentTopic(
            source="manual",
            title=prompt,
            description=params.get("description", ""),
            target_platform=params.get("platform", "douyin"),
            content_type=params.get("content_type", "short_video"),
            keywords=params.get("keywords", []),
        )
        brief = await self._analyze_topic(topic)
        results["brief"] = brief.model_dump()

        # Step 2: 脚本生成
        logger.info("[Pipeline] Step 2: 生成视频脚本")
        script = await self._generate_script(brief)
        results["script"] = script.model_dump()

        # Step 3: 视频渲染（如果需要）
        if params.get("render_video", True):
            logger.info("[Pipeline] Step 3: 渲染视频")
            video = await self._render_video_from_script(script, params)
            results["video"] = video.model_dump()
        else:
            results["video"] = {"skipped": True, "reason": "render_video=False"}

        # Step 4: 配图/封面生成
        if params.get("generate_thumbnail", True):
            logger.info("[Pipeline] Step 4: 生成封面图")
            thumbnail = await self._generate_thumbnail(script, params)
            results["thumbnail"] = thumbnail
        else:
            results["thumbnail"] = {"skipped": True}

        # Step 5: 文案优化
        logger.info("[Pipeline] Step 5: 优化发布文案")
        refined_caption = await self._refine_caption(script, topic.target_platform)
        results["refined_caption"] = refined_caption

        # Step 6: 打包
        package = ContentPackage(
            title=script.title,
            caption=refined_caption,
            hashtags=script.hashtags,
            video_path=results.get("video", {}).get("video_path"),
            thumbnail_path=results.get("thumbnail", {}).get("image_path"),
            target_platforms=[topic.target_platform],
            status="ready",
        )
        results["package"] = package.model_dump()

        return {"success": True, "output": json.dumps(results, ensure_ascii=False, indent=2)}

    # ============================================================
    # 各环节实现
    # ============================================================

    async def _analyze_topic(self, topic: ContentTopic) -> ContentBrief:
        """Step 1: 选题分析"""
        prompt = TOPIC_ANALYSIS_PROMPT.format(
            title=topic.title,
            description=topic.description,
            platform=topic.target_platform,
            keywords=", ".join(topic.keywords),
        )
        result = await self._call_llm(prompt, "qwen3:8b")
        try:
            data = self._parse_json(result)
            return ContentBrief(
                topic=topic,
                angle=data.get("angle", ""),
                target_audience=data.get("target_audience", ""),
                estimated_duration_sec=data.get("estimated_duration_sec", 60),
                style=data.get("style", "informative"),
                hook_strategy=data.get("hook_strategy", ""),
            )
        except Exception as e:
            logger.error(f"选题分析解析失败: {e}")
            return ContentBrief(topic=topic, angle=topic.title)

    async def _generate_script(self, brief: ContentBrief) -> ScriptOutput:
        """Step 2: 脚本生成"""
        prompt = SCRIPT_GENERATION_PROMPT.format(
            title=brief.topic.title,
            angle=brief.angle,
            audience=brief.target_audience,
            duration=brief.estimated_duration_sec,
            style=brief.style,
            hook_strategy=brief.hook_strategy,
            platform=brief.topic.target_platform,
        )
        result = await self._call_llm(prompt, "qwen3:8b")
        try:
            data = self._parse_json(result)
            return ScriptOutput(
                title=data.get("title", brief.topic.title),
                hook=data.get("hook", ""),
                body_sections=data.get("body_sections", []),
                cta=data.get("cta", ""),
                total_duration_sec=data.get("total_duration_sec", 60),
                hashtags=data.get("hashtags", []),
                caption=data.get("caption", ""),
            )
        except Exception as e:
            logger.error(f"脚本解析失败: {e}")
            return ScriptOutput(title=brief.topic.title)

    async def _render_video_from_script(self, script: ScriptOutput, params: dict) -> VideoRenderResult:
        """Step 3: 从脚本渲染视频（ComfyUI）"""
        try:
            async with httpx.AsyncClient(timeout=600) as client:
                # 将脚本转为 ComfyUI 工作流输入
                sections_text = "\n".join([
                    f"[{s['section_title']}] {s['visual_desc']}"
                    for s in script.body_sections
                ])

                resp = await client.post(
                    f"{self.comfyui_url}/prompt",
                    json={
                        "prompt": sections_text,
                        "workflow": params.get("comfyui_workflow", "wan2.1_text2video.json"),
                    },
                )

                if resp.status_code == 200:
                    job_id = resp.json().get("prompt_id")
                    output_path = f"/data/videos/{script.title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
                    return VideoRenderResult(
                        success=True,
                        video_path=output_path,
                        duration_sec=script.total_duration_sec,
                    )
                else:
                    return VideoRenderResult(success=False, error=f"ComfyUI error: {resp.status_code}")
        except httpx.ConnectError:
            return VideoRenderResult(success=False, error="ComfyUI not reachable")
        except Exception as e:
            return VideoRenderResult(success=False, error=str(e))

    async def _generate_thumbnail(self, script: ScriptOutput, params: dict) -> dict:
        """Step 4: 生成封面图（SD WebUI）"""
        # 用脚本标题和风格生成封面 prompt
        thumbnail_prompt = f"professional thumbnail for video: {script.title}, {script.hook}, clean layout, bold text area, eye-catching colors, 16:9 aspect ratio"
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{self.sd_url}/sdapi/v1/txt2img",
                    json={
                        "prompt": thumbnail_prompt,
                        "steps": 20,
                        "width": 1280,
                        "height": 720,
                    },
                )
                if resp.status_code == 200:
                    image_path = f"/data/thumbnails/{script.title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    return {"success": True, "image_path": image_path}
                else:
                    return {"success": False, "error": f"SD WebUI error: {resp.status_code}"}
        except httpx.ConnectError:
            return {"success": False, "error": "SD WebUI not reachable"}

    async def _refine_caption(self, script: ScriptOutput, platform: str) -> str:
        """Step 5: 优化发布文案"""
        prompt = CAPTION_REFINE_PROMPT.format(
            caption=script.caption,
            title=script.title,
            hashtags=", ".join(script.hashtags),
            platform=platform,
        )
        result = await self._call_llm(prompt, "qwen3:8b")
        # 提取纯文本（去除可能的 JSON 包裹）
        return self._strip_json_wrapper(result)

    # ============================================================
    # 快捷任务
    # ============================================================

    async def _generate_script_only(self, prompt: str, params: dict) -> dict:
        """仅生成脚本"""
        topic = ContentTopic(
            title=prompt,
            target_platform=params.get("platform", "douyin"),
            keywords=params.get("keywords", []),
        )
        brief = await self._analyze_topic(topic)
        script = await self._generate_script(brief)
        return {"success": True, "output": json.dumps(script.model_dump(), ensure_ascii=False, indent=2)}

    async def _render_video_only(self, prompt: str, params: dict) -> dict:
        """仅渲染视频（需要已有脚本）"""
        script_data = params.get("script", {})
        script = ScriptOutput(**script_data) if script_data else ScriptOutput(title=prompt)
        video = await self._render_video_from_script(script, params)
        return {"success": video.success, "output": video.model_dump(), "error": video.error}

    async def _generate_caption_only(self, prompt: str, params: dict) -> dict:
        """仅生成文案"""
        platform = params.get("platform", "douyin")
        caption_prompt = f"为以下主题生成{platform}平台的发布文案（含标题、正文、标签）：\n{prompt}"
        result = await self._call_llm(caption_prompt, "qwen3:8b")
        return {"success": True, "output": result}

    async def _trending_to_video(self, params: dict) -> dict:
        """热点 → 视频（自动抓取热点 → 分析 → 生成脚本）"""
        # TODO: 接入 Crawler Agent 抓取热点
        trending_topic = params.get("topic", "今日热点")
        return await self._full_pipeline(
            f"根据热点话题制作视频：{trending_topic}",
            params,
        )

    async def _rss_to_content(self, params: dict) -> dict:
        """RSS → 内容（自动抓取 RSS → 提取信息 → 生成内容）"""
        rss_path = params.get("rss_path", "")
        if not rss_path:
            return {"success": False, "error": "Missing rss_path"}

        # 抓取 RSS
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(f"{self.rsshub_url}{rss_path}")
                if resp.status_code != 200:
                    return {"success": False, "error": f"RSS fetch failed: {resp.status_code}"}
                rss_content = resp.text[:3000]
        except Exception as e:
            return {"success": False, "error": str(e)}

        # 用 LLM 提取选题并生成内容
        extract_prompt = f"从以下 RSS 内容中提取最有价值的选题，生成一个短视频脚本：\n\n{rss_content}"
        result = await self._call_llm(extract_prompt, "qwen3:8b")
        return {"success": True, "output": result, "rss_source": rss_path}

    async def _full_publish(self, prompt: str, params: dict) -> dict:
        """完整发布流程（生成 + 渲染 + 分发指令）"""
        pipeline_result = await self._full_pipeline(prompt, params)
        # TODO: 接入各平台 API 实际发布
        return pipeline_result

    # ============================================================
    # LLM 调用工具
    # ============================================================

    async def _call_llm(self, prompt: str, model: str = "qwen3:8b") -> str:
        """调用 Ollama LLM"""
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                    },
                )
                if resp.status_code == 200:
                    return resp.json().get("message", {}).get("content", "")
                else:
                    logger.error(f"LLM error: {resp.status_code}")
                    return ""
        except httpx.ConnectError:
            logger.error("Ollama not reachable")
            return ""

    @staticmethod
    def _parse_json(text: str) -> dict:
        """解析 LLM 输出中的 JSON"""
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            text = text.rsplit("```", 1)[0] if "```" in text else text
        # 尝试找到 JSON 块
        if "{\n" in text:
            start = text.index("{\n")
            end = text.rindex("}") + 1
            text = text[start:end]
        return json.loads(text)

    @staticmethod
    def _strip_json_wrapper(text: str) -> str:
        """去除 JSON 包裹，返回纯文本"""
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            text = text.rsplit("```", 1)[0] if "```" in text else text
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                # 尝试提取文本字段
                for key in ["content", "text", "caption", "result"]:
                    if key in data and isinstance(data[key], str):
                        return data[key]
            if isinstance(data, str):
                return data
        except json.JSONDecodeError:
            pass
        return text


# ============================================================
# 工厂函数
# ============================================================

def create_content_pipeline_agent(
    machine_name: str = "Mac Mini",
    pm_agent_url: str = "http://100.64.0.1:8080",
    port: int = 8086,
    user_id: str = "default",
    ollama_url: str = "http://localhost:11434",
    comfyui_url: str = "http://100.64.0.4:8188",  # Win 笔记本 ComfyUI
    sd_url: str = "http://100.64.0.4:7860",       # Win 笔记本 SD WebUI
) -> ContentPipelineAgent:
    config = WorkerConfig(
        agent_type="content_pipeline_agent",
        machine_name=machine_name,
        agent_port=port,
        pm_agent_url=pm_agent_url,
        user_id=user_id,
    )
    agent = ContentPipelineAgent(config)
    agent.ollama_url = ollama_url
    agent.comfyui_url = comfyui_url
    agent.sd_url = sd_url
    return agent
