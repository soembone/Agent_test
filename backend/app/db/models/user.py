from sqlalchemy import Boolean, Column, Integer, String, DateTime, text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base_class import Base

class User(Base):
    __tablename__ = "users"
    __table_args__ = {'comment': 'Stores user information for authentication and authorization'}
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=True) 
    hashed_password = Column(String, nullable=False)
    username = Column(String, unique=True, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=text("date_trunc('second', now())"))

    review_sessions = relationship("ReviewSession", back_populates="owner")