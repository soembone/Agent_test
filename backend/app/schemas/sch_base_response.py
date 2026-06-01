from typing import TypeVar, Generic
from pydantic import BaseModel, Field

DataType = TypeVar('DataType')

# 通用API响应模型
class BaseResponse(BaseModel, Generic[DataType]):
    code: int = Field(default=0, description="状态码")
    msg: str = Field(default="成功", description="响应消息")
    data: DataType # data 字段的类型由 DataType决定

    class Config:
        from_attributes = True
        use_enum_values = True 

# 带计数的响应模型（用于列表查询）
class BaseResponseWithCount(BaseModel, Generic[DataType]):
    code: int = Field(default=0, description="状态码")
    msg: str = Field(default="成功", description="响应消息")
    count: int = Field(description="总数量")
    data: DataType # data 字段的类型由 DataType决定

    class Config:
        from_attributes = True
        use_enum_values = True