#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:20
@Author  : gjw199513
@File    : resume_builder.py
"""
import os
import tempfile
from typing import Optional, List, Dict, Any
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from internal.lib.helper import add_attribute


class ResumeBuilderArgsSchema(BaseModel):
    name: str = Field(description="个人姓名")
    email: str = Field(description="联系邮箱")
    phone: str = Field(description="联系电话", default="")
    summary: str = Field(description="个人简介", default="")
    skills: str = Field(description="技能列表，用逗号分隔", default="")
    education: str = Field(description="教育经历，格式: '学校名称,专业,学位,开始年份-结束年份;'，多条记录用分号分隔", default="")
    experience: str = Field(description="工作经历，格式: '公司名称,职位,开始年份-结束年份,工作描述;'，多条记录用分号分隔", default="")
    template: str = Field(description="简历模板类型，可选项: 'professional', 'creative', 'simple'", default="professional")


class ResumeBuilderTool(BaseTool):
    """简历生成工具实现"""
    name = "resume_builder"
    description = "一个生成专业简历的工具，支持不同模板风格，生成Word格式的简历文件。"
    args_schema = ResumeBuilderArgsSchema
    
    def __init__(self, output_dir=None, **kwargs):
        super().__init__(**kwargs)
        self.output_dir = output_dir or tempfile.gettempdir()
        
    def _run(self, name: str, email: str, phone: str = "", summary: str = "", 
             skills: str = "", education: str = "", experience: str = "", 
             template: str = "professional") -> str:
        """生成简历文档"""
        # 创建文档
        doc = Document()
        
        # 根据模板类型选择不同的样式
        if template == "professional":
            self._create_professional_template(doc, name, email, phone, summary, skills, education, experience)
        elif template == "creative":
            self._create_creative_template(doc, name, email, phone, summary, skills, education, experience)
        else:  # simple as default
            self._create_simple_template(doc, name, email, phone, summary, skills, education, experience)
        
        # 保存文档
        filename = f"{name}_resume.docx"
        file_path = os.path.join(self.output_dir, filename)
        doc.save(file_path)
        
        return f"简历已生成: {file_path}"
    
    def _create_professional_template(self, doc, name, email, phone, summary, skills, education, experience):
        """专业风格模板"""
        # 添加标题
        title = doc.add_heading('', 0)
        title_run = title.add_run(name)
        title_run.font.size = Pt(24)
        title_run.font.color.rgb = RGBColor(0, 51, 102)
        
        # 添加联系信息
        contact_info = doc.add_paragraph()
        contact_info.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_info.add_run(f"邮箱: {email}").bold = True
        if phone:
            contact_info.add_run(f" | 电话: {phone}").bold = True
        
        # 添加分隔线
        doc.add_paragraph().add_run('_' * 80)
        
        # 添加个人简介
        if summary:
            doc.add_heading('个人简介', level=1)
            doc.add_paragraph(summary)
        
        # 添加技能
        if skills:
            doc.add_heading('专业技能', level=1)
            skill_list = [skill.strip() for skill in skills.split(',')]
            skill_para = doc.add_paragraph(style='List Bullet')
            for skill in skill_list:
                skill_para.add_run(f"{skill}  ")
        
        # 添加教育经历
        if education:
            doc.add_heading('教育经历', level=1)
            edu_list = [edu.strip() for edu in education.split(';') if edu.strip()]
            for edu in edu_list:
                parts = edu.split(',')
                if len(parts) >= 3:
                    p = doc.add_paragraph(style='List Bullet')
                    p.add_run(f"{parts[0]}").bold = True
                    p.add_run(f", {parts[1]}, {parts[2]}")
                    if len(parts) > 3:
                        p.add_run(f" ({parts[3]})")
        
        # 添加工作经历
        if experience:
            doc.add_heading('工作经历', level=1)
            exp_list = [exp.strip() for exp in experience.split(';') if exp.strip()]
            for exp in exp_list:
                parts = exp.split(',')
                if len(parts) >= 3:
                    p = doc.add_paragraph(style='List Bullet')
                    p.add_run(f"{parts[0]} - {parts[1]}").bold = True
                    p.add_run(f" ({parts[2]})")
                    if len(parts) > 3:
                        desc = doc.add_paragraph(parts[3])
                        desc.style = 'List Paragraph'
                        desc.paragraph_format.left_indent = Inches(0.5)
    
    def _create_creative_template(self, doc, name, email, phone, summary, skills, education, experience):
        """创意风格模板"""
        # 添加标题
        title = doc.add_heading('', 0)
        title_run = title.add_run(name)
        title_run.font.size = Pt(28)
        title_run.font.color.rgb = RGBColor(153, 0, 0)
        
        # 添加联系信息
        contact_info = doc.add_paragraph()
        contact_info.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_info.add_run(f"{email}").italic = True
        if phone:
            contact_info.add_run(f" | {phone}").italic = True
        
        # 添加个人简介
        if summary:
            doc.add_heading('关于我', level=1)
            summary_para = doc.add_paragraph()
            summary_para.add_run(summary).italic = True
        
        # 添加技能
        if skills:
            doc.add_heading('我的技能', level=1)
            skill_list = [skill.strip() for skill in skills.split(',')]
            for skill in skill_list:
                p = doc.add_paragraph(style='List Bullet')
                p.add_run(skill)
        
        # 添加教育经历
        if education:
            doc.add_heading('教育背景', level=1)
            edu_list = [edu.strip() for edu in education.split(';') if edu.strip()]
            for edu in edu_list:
                parts = edu.split(',')
                if len(parts) >= 3:
                    p = doc.add_paragraph()
                    p.add_run(f"{parts[0]}").bold = True
                    p.add_run(f"\n{parts[1]} - {parts[2]}")
                    if len(parts) > 3:
                        p.add_run(f"\n{parts[3]}")
        
        # 添加工作经历
        if experience:
            doc.add_heading('职业生涯', level=1)
            exp_list = [exp.strip() for exp in experience.split(';') if exp.strip()]
            for exp in exp_list:
                parts = exp.split(',')
                if len(parts) >= 3:
                    p = doc.add_paragraph()
                    p.add_run(f"{parts[0]}").bold = True
                    p.add_run(f"\n{parts[1]} | {parts[2]}")
                    if len(parts) > 3:
                        p.add_run(f"\n{parts[3]}")
    
    def _create_simple_template(self, doc, name, email, phone, summary, skills, education, experience):
        """简约风格模板"""
        # 添加标题
        title = doc.add_heading(name, 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # 添加联系信息
        contact_info = doc.add_paragraph()
        contact_info.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_info.add_run(email)
        if phone:
            contact_info.add_run(f" | {phone}")
        
        # 添加分隔线
        doc.add_paragraph().add_run('_' * 80)
        
        # 添加个人简介
        if summary:
            doc.add_heading('简介', level=2)
            doc.add_paragraph(summary)
        
        # 添加技能
        if skills:
            doc.add_heading('技能', level=2)
            doc.add_paragraph(skills.replace(',', ' | '))
        
        # 添加教育经历
        if education:
            doc.add_heading('教育', level=2)
            edu_list = [edu.strip() for edu in education.split(';') if edu.strip()]
            for edu in edu_list:
                parts = edu.split(',')
                if len(parts) >= 3:
                    p = doc.add_paragraph()
                    p.add_run(f"{parts[0]}, {parts[1]}, {parts[2]}")
                    if len(parts) > 3:
                        p.add_run(f" ({parts[3]})")
        
        # 添加工作经历
        if experience:
            doc.add_heading('经验', level=2)
            exp_list = [exp.strip() for exp in experience.split(';') if exp.strip()]
            for exp in exp_list:
                parts = exp.split(',')
                if len(parts) >= 3:
                    p = doc.add_paragraph()
                    p.add_run(f"{parts[0]}, {parts[1]}, {parts[2]}")
                    if len(parts) > 3:
                        doc.add_paragraph(parts[3])


@add_attribute("args_schema", ResumeBuilderArgsSchema)
def resume_builder(**kwargs) -> BaseTool:
    """返回简历生成工具"""
    return ResumeBuilderTool(args_schema=ResumeBuilderArgsSchema, **kwargs) 