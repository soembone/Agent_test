from typing import Any, List, Dict
import json
import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text
from langchain_core.messages import HumanMessage

from app.api.v1 import deps
from app.db import crud
from app.db.db_session import get_db, get_datasets_db
from app.schemas.sch_user import User
from app.schemas.sch_smart_analysis import (
    SmartAnalysisRequest, 
    SmartAnalysisResponse,
    SmartAnalysisResultCreate,
    SmartAnalysisResultResponse
)
from app.schemas.sch_base_response import BaseResponse
from app.ai_components.customLLM import SiliconFlowLLM
from app.ai_components.customPrompts import CustomPrompt
from app.core.config import settings, get_logger

logger = get_logger(__name__)

router = APIRouter()

def clean_llm_response(response: str) -> str:
    """清理LLM返回的代码块标记"""
    response = response.strip()
    # 移除 ```sql ... ``` 或 ```json ... ```
    response = re.sub(r'^```\w*\s*', '', response)
    response = re.sub(r'\s*```$', '', response)
    return response.strip()

@router.post("/chart", response_model=BaseResponse[SmartAnalysisResponse])
async def generate_chart(
    *,
    db: Session = Depends(get_db),
    datasets_db: Session = Depends(get_datasets_db),
    request_data: SmartAnalysisRequest,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    智能图表生成：根据用户问题和数据生成SQL和ECharts配置
    """
    # 1. 获取审查会话并验证权限
    review_session = crud.review_session_manager.get(db=db, id=request_data.review_session_id)
    if not review_session:
        raise HTTPException(status_code=404, detail="审查会话不存在")
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="权限不足")

    # 2. 获取数据表Schema
    schema_info = review_session.datasets_schema_for_prompt
    if not schema_info:
        raise HTTPException(status_code=400, detail="无法获取数据表的Schema信息，请确保已上传数据文件并完成解析")

    # 3. 初始化LLM
    llm = SiliconFlowLLM(model_name=settings.LLM_MODEL_NAME, streaming=False)

    # 4. 生成SQL
    sql_prompt = CustomPrompt.DATA_ANALYSIS_SQL_GENERATOR.value.format(
        schema_info=schema_info,
        query=request_data.query
    )
    
    try:
        # 使用 ainvoke 异步调用，注意 SiliconFlowLLM.ainvoke 需要 List[BaseMessage]
        sql_response = await llm.ainvoke([HumanMessage(content=sql_prompt)])
        sql_query = clean_llm_response(sql_response)
        logger.info(f"Generated SQL: {sql_query}")
    except Exception as e:
        logger.error(f"SQL generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"SQL生成失败: {str(e)}")

    # 5. 执行SQL
    # 安全检查：简单的关键词过滤，防止非SELECT操作
    if not sql_query.upper().startswith("SELECT"):
         raise HTTPException(status_code=400, detail="生成的SQL不是查询语句，操作被拒绝")
    
    try:
        result = datasets_db.execute(text(sql_query))
        keys = result.keys()
        data = [dict(zip(keys, row)) for row in result.fetchall()]
        data_for_prompt = data
    except Exception as e:
        logger.error(f"SQL execution failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"SQL执行失败: {str(e)}")

    if not data:
        return BaseResponse(code=0, msg="查询结果为空", data=SmartAnalysisResponse(
            sql_query=sql_query,
            data=[],
            echarts_option={}
        ))

    # 6. 生成ECharts Option
    echart_prompt = CustomPrompt.DATA_ANALYSIS_ECHART_GENERATOR.value.format(
        query=request_data.query,
        data=json.dumps(data_for_prompt, ensure_ascii=False, default=str)
    )

    try:
        echart_response = await llm.ainvoke([HumanMessage(content=echart_prompt)])
        echart_json_str = clean_llm_response(echart_response)
        echarts_option = json.loads(echart_json_str)
    except json.JSONDecodeError:
        logger.error(f"ECharts JSON parsing failed. Response: {echart_json_str}")
        # 尝试修复或直接返回错误，这里简单处理
        raise HTTPException(status_code=500, detail="生成的图表配置解析失败")
    except Exception as e:
        logger.error(f"ECharts generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"图表配置生成失败: {str(e)}")

    return BaseResponse(code=0, msg="成功", data=SmartAnalysisResponse(
        sql_query=sql_query,
        data=data, # 返回完整数据给前端
        echarts_option=echarts_option
    ))

@router.post("/save", response_model=BaseResponse[SmartAnalysisResultResponse])
def save_chart(
    *,
    db: Session = Depends(get_db),
    result_in: SmartAnalysisResultCreate,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    保存智能分析图表结果
    """
    # Check permission
    review_session = crud.review_session_manager.get(db=db, id=result_in.review_session_id)
    if not review_session:
         raise HTTPException(status_code=404, detail="审查会话不存在")
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="权限不足")
    
    result = crud.smart_analysis_result_manager.create(db=db, obj_in=result_in)
    return BaseResponse(code=0, msg="保存成功", data=result)

@router.get("/list", response_model=BaseResponse[List[SmartAnalysisResultResponse]])
def list_charts(
    *,
    db: Session = Depends(get_db),
    review_session_id: int,
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    获取指定审查会话的已保存图表列表
    """
    review_session = crud.review_session_manager.get(db=db, id=review_session_id)
    if not review_session:
         raise HTTPException(status_code=404, detail="审查会话不存在")
    if review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="权限不足")

    results = crud.smart_analysis_result_manager.get_by_session(
        db=db, review_session_id=review_session_id, skip=skip, limit=limit
    )
    return BaseResponse(code=0, msg="获取成功", data=results)

@router.delete("/{id}", response_model=BaseResponse[Any])
def delete_chart(
    *,
    db: Session = Depends(get_db),
    id: int,
    current_user: User = Depends(deps.get_current_active_user),
) -> Any:
    """
    删除已保存的图表
    """
    result = crud.smart_analysis_result_manager.get(db=db, id=id)
    if not result:
        raise HTTPException(status_code=404, detail="图表记录不存在")
    
    review_session = crud.review_session_manager.get(db=db, id=result.review_session_id)
    if review_session and review_session.owner_id != current_user.id and not crud.user_manager.is_superuser(current_user):
        raise HTTPException(status_code=403, detail="权限不足")
        
    crud.smart_analysis_result_manager.remove(db=db, id=id)
    return BaseResponse(code=0, msg="删除成功", data=None)
