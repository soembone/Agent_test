# This script is used to create database tables for the FastAPI application.
import sys
import os

current_file_dir = os.path.dirname(os.path.abspath(__file__)) 
project_root_app_dir = os.path.dirname(current_file_dir)
project_root_backend_dir = os.path.dirname(project_root_app_dir) 

sys.path.insert(0, project_root_app_dir) # Changed from project_root_backend_dir

import app.db 
from app.db.base_class import Base
from app.core.config import settings 
from sqlalchemy import create_engine

DATABASE_URL_FROM_SETTINGS = settings.DATABASE_URL
engine = create_engine(DATABASE_URL_FROM_SETTINGS)

print(f"Attempting to create database tables for: {DATABASE_URL_FROM_SETTINGS}")
Base.metadata.create_all(bind=engine) 
print("Database tables should be created successfully (if they didn't already exist).")
print("Registered tables in metadata:", list(Base.metadata.tables.keys()))