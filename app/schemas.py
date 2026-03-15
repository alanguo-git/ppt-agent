from typing import List

from pydantic import BaseModel, Field


class GeneratePPTRequest(BaseModel):
    user_requirement: str = Field(..., description="用户输入的 PPT 制作需求")
    style: str = Field(default="科技风", description="期望的视觉风格，如科技风、商务风")
    language: str = Field(default="zh-CN", description="输出语言")


class SearchEvidence(BaseModel):
    title: str
    snippet: str
    source: str


class SlideOutlineItem(BaseModel):
    title: str
    key_points: List[str]
    notes: str = ""


class LayoutSuggestion(BaseModel):
    slide_title: str
    template_name: str
    layout_pattern: str
    font_choice: str
    color_palette: List[str]
    visual_elements: List[str]


class ValidationResult(BaseModel):
    is_valid: bool
    issues: List[str]
    improvements: List[str]


class GeneratePPTResponse(BaseModel):
    executive_summary: str
    style: str
    outline: List[SlideOutlineItem]
    visual_plan: List[LayoutSuggestion]
    validation: ValidationResult
    references: List[SearchEvidence]
    next_actions: List[str]
