from typing import List, Any
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db, get_current_user
from app.db.crud.crud_risk_item import risk_item_manager
from app.db.crud.crud_review_session import review_session_manager
from app.db.crud.crud_report_result import report_result_manager
from app.db.crud.crud_user import user_manager
from app.ai_components.report_generator_ai import create_report_generator
from app.schemas.sch_base_response import BaseResponse
from app.schemas.sch_report import (
    ReportGenerationRequest,
    ReportData,
    SummaryReportRequest,
    SummaryReportData,
    ReportTemplateData,
    SupervisionReport,
    ReportResultCreate,
    ReportResultResponse
)
from app.schemas.sch_user import User
from app.core.config import get_logger

logger = get_logger(__name__)
router = APIRouter()


@router.post("/generate", response_model=BaseResponse[ReportData])
async def generate_supervision_report(
    request: ReportGenerationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    生成专项监督工作报告。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        路径参数：无
        请求体：{
            "review_session_id": 1,             // 必需，审查会话ID
            "additional_context": "string",     // 可选，补充上下文信息
        }
        响应体：{
            "code": 0,
            "msg": "报告生成成功",
            "data": {
                "report": {                     // 结构化报告数据
                    "title": "专项监督工作报告",
                    "date": "2025-06-05",
                    "basic_situation": {
                        "title": "一、开展监督检查的基本情况",
                        "content": "详细内容...",
                        "subsections": []
                    },
                    "main_problems": {
                        "title": "二、监督检查工作中发现的主要问题",
                        "content": "详细内容...",
                        "subsections": []
                    },
                    "problem_handling": {
                        "title": "三、问题处置情况", 
                        "content": "详细内容...",
                        "subsections": []
                    },
                    "suggestions": {
                        "title": "四、意见和建议",
                        "content": "详细内容...",
                        "subsections": []
                    }
                },
                "markdown_content": "# 专项监督工作报告\n..."
            }
        }
    """
    try:
        logger.info(f"用户 {current_user.username} 请求生成报告，会话ID：{request.review_session_id}")
        
        # 验证审查会话是否存在
        review_session = review_session_manager.get(db, id=request.review_session_id)
        if not review_session:
            raise HTTPException(status_code=404, detail="审查会话不存在")
        
        # 获取设置向导数据
        setting_guide_data = review_session_manager.get_setting_json(
            db, review_session_id=request.review_session_id
        )
        if not setting_guide_data:
            logger.warning("该审查会话未设置向导数据，将使用默认设置")
            setting_guide_data = {}
        
        # 获取风险统计信息
        risk_stats = risk_item_manager.get_stats_by_review_session(
            db, review_session_id=request.review_session_id
        )
        
        # 获取具体风险项目
        risk_items = risk_item_manager.get_multi_by_review_session(
            db, review_session_id=request.review_session_id, limit=1000
        )
        
        generator = await create_report_generator()
        
        report = await generator.agenerate_supervision_report(
            setting_guide_data=setting_guide_data,
            risk_stats=risk_stats,
            risk_items=risk_items,
            additional_context=request.additional_context
        )
        
        report_data = ReportData(
            report=SupervisionReport(
                title=report.title,
                date=report.date,
                basic_situation=report.basic_situation,
                main_problems=report.main_problems,
                problem_handling=report.problem_handling,
                suggestions=report.suggestions
            ),
            markdown_content=report.to_markdown()
        )
        
        return BaseResponse(code=0, msg="报告生成成功", data=report_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"生成报告失败：{str(e)}")
        raise HTTPException(status_code=500, detail=f"生成报告失败：{str(e)}")


@router.post("/summary", response_model=BaseResponse[SummaryReportData])
async def generate_summary_report(
    request: SummaryReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    生成多个会话的汇总报告。
        请求头：Authorization: Bearer <access_token>
                Content-Type: application/json
        路径参数：无
        请求体：{
            "review_session_ids": [1, 2, 3],    // 必需，审查会话ID列表
            "title": "综合监督工作报告"         // 可选，报告标题，默认"综合监督工作报告"
        }
        响应体：{
            "code": 0,
            "msg": "汇总报告生成成功",
            "data": {
                "content": "# 综合监督工作报告\n\n## 总体概况\n..."  // 汇总报告内容（Markdown格式）
            }
        }
    """
    try:
        logger.info(f"用户 {current_user.username} 请求生成汇总报告，会话数量：{len(request.review_session_ids)}")
        
        # 收集所有会话的数据
        sessions_data = []
        
        for session_id in request.review_session_ids:
            # 验证会话是否存在
            review_session = review_session_manager.get(db, id=session_id)
            if not review_session:
                logger.warning(f"审查会话 {session_id} 不存在，跳过")
                continue
            
            # 获取风险统计
            risk_stats = risk_item_manager.get_stats_by_review_session(
                db, review_session_id=session_id
            )
            
            # 获取风险项目用于分析类别
            risk_items = risk_item_manager.get_multi_by_review_session(
                db, review_session_id=session_id, limit=1000
            )
            
            # 统计主要问题类别
            categories = set()
            for risk in risk_items:
                if risk.category:
                    categories.add(risk.category)
            
            session_data = {
                "session_id": session_id,
                "project_name": review_session.topic or f"审查会话{session_id}",
                "total_risks": risk_stats.total_count,
                "verified_risks": risk_stats.verified_count,
                "accepted_risks": risk_stats.accepted_count,
                "main_categories": list(categories)
            }
            sessions_data.append(session_data)
        
        if not sessions_data:
            raise HTTPException(status_code=404, detail="没有找到有效的审查会话")
        
        # 异步生成汇总报告
        generator = await create_report_generator()
        summary_content = await generator.agenerate_summary_report(sessions_data)
        
        return BaseResponse(
            code=0,
            msg="汇总报告生成成功",
            data=SummaryReportData(content=summary_content)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"生成汇总报告失败：{str(e)}")
        raise HTTPException(status_code=500, detail=f"生成汇总报告失败：{str(e)}")


@router.get("/template", response_model=BaseResponse[ReportTemplateData])
async def get_report_template(
    current_user: User = Depends(get_current_user)
):
    """
    获取报告模板信息。
        请求头：Authorization: Bearer <access_token>
        路径参数：无
        请求参数：无
        响应体：{
            "code": 0,
            "msg": "获取模板信息成功",
            "data": {
                "title": "专项监督工作报告模板",
                "sections": [
                    {
                        "section": "一、开展监督检查的基本情况",
                        "description": "基于设置向导信息，说明监督的背景、目的、范围、时间等"
                    },
                    ...
                ],
                "data_sources": [
                    "设置向导配置信息",
                    ...
                ]
            }
        }
    """
    template_data = ReportTemplateData(
        title="专项监督工作报告模板",
        sections=[
            {
                "section": "一、开展监督检查的基本情况",
                "description": "基于设置向导信息，说明监督的背景、目的、范围、时间等"
            },
            {
                "section": "二、监督检查工作中发现的主要问题",
                "description": "基于风险清单，分类汇总发现的问题"
            },
            {
                "section": "三、问题处置情况",
                "description": "说明各类问题的处置方式和进展"
            },
            {
                "section": "四、意见和建议",
                "description": "基于发现的问题提出针对性建议"
            }
        ],
        data_sources=[
            "设置向导配置信息",
            "风险清单统计数据",
            "具体风险项目详情",
            "用户补充上下文"
        ]
    )
    
    return BaseResponse(code=0, msg="获取模板信息成功", data=template_data)

@router.post("/save", response_model=BaseResponse[ReportResultResponse])
def save_report(
    *,
    db: Session = Depends(get_db),
    result_in: ReportResultCreate,
    current_user: User = Depends(get_current_user),
) -> Any:
    """保存生成的报告"""
    review_session = review_session_manager.get(db=db, id=result_in.review_session_id)
    if not review_session:
        raise HTTPException(status_code=404, detail="审查会话不存在")
    if review_session.owner_id != current_user.id and not user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="没有权限操作此会话")
    
    result = report_result_manager.create(db=db, obj_in=result_in)
    return BaseResponse(code=0, msg="保存成功", data=result)

@router.get("/list", response_model=BaseResponse[List[ReportResultResponse]])
def list_reports(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
) -> Any:
    """获取指定审查会话的已保存报告列表"""
    review_session = review_session_manager.get(db=db, id=review_session_id)
    if not review_session:
        raise HTTPException(status_code=404, detail="审查会话不存在")
    if review_session.owner_id != current_user.id and not user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="没有权限查看此会话")
    
    results = report_result_manager.get_by_session(db=db, review_session_id=review_session_id, skip=skip, limit=limit)
    return BaseResponse(code=0, msg="获取成功", data=results)

@router.delete("/{id}", response_model=BaseResponse[Any])
def delete_report(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """删除已保存的报告"""
    result = report_result_manager.get(db=db, id=id)
    if not result:
        raise HTTPException(status_code=404, detail="报告不存在")
    
    review_session = review_session_manager.get(db=db, id=result.review_session_id)
    if review_session and review_session.owner_id != current_user.id and not user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="没有权限删除此报告")
    
    report_result_manager.remove(db=db, id=id)
    return BaseResponse(code=0, msg="删除成功", data=None)

@router.get("/{id}", response_model=BaseResponse[ReportResultResponse])
def get_report(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(get_current_user),
) -> Any:
    """获取单个报告详情"""
    result = report_result_manager.get(db=db, id=id)
    if not result:
        raise HTTPException(status_code=404, detail="报告不存在")

    review_session = review_session_manager.get(db=db, id=result.review_session_id)
    if review_session and review_session.owner_id != current_user.id and not user_manager.is_superuser(current_user):
         raise HTTPException(status_code=403, detail="没有权限查看此报告")

    return BaseResponse(code=0, msg="获取成功", data=result)