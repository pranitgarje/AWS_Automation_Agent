import os
import boto3
from typing import TypedDict, Annotated, Optional, List, Dict, Any
from dotenv import load_dotenv

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from aws_tools import get_all_aws_tools
load_dotenv()

# ---------- MODEL ----------
model = ChatGoogleGenerativeAI(model="gemini-1.5-flash-latest", temperature=0)

# ---------- TOOL 1: LIST BUCKETS ----------
class ListS3BucketsInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None, description="AWS Access Key ID")
    aws_secret_access_key: Optional[str] = Field(None, description="AWS Secret Access Key")

@tool(args_schema=ListS3BucketsInput)
def list_s3_buckets(aws_access_key_id: str, aws_secret_access_key: str) -> list:
    """List all S3 buckets in the AWS account."""
    try:
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key
        )
        response = s3_client.list_buckets()
        return [bucket['Name'] for bucket in response.get('Buckets', [])]
    except Exception as e:
        return [f"An error occurred: {type(e).__name__}: {str(e)}"]

# ---------- TOOL 2: CREATE BUCKET ----------
class CreateBucketInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None, description="AWS Access Key ID")
    aws_secret_access_key: Optional[str] = Field(None, description="AWS Secret Access Key")
    bucket_name: str = Field(..., description="Unique name for the new S3 bucket")
    region: str = Field("us-east-1", description="AWS region for the S3 bucket (e.g., us-east-1, ap-south-1)")

@tool(args_schema=CreateBucketInput)
def create_s3_bucket(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    bucket_name: str,
    region: str = "us-east-1"
) -> dict:
    """Create a new S3 bucket in a specific AWS region."""
    s3_client = boto3.client(
        "s3",
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key,
        region_name=region
    )
    try:
        create_args = {"Bucket": bucket_name}
        if region != "us-east-1":
            create_args["CreateBucketConfiguration"] = {"LocationConstraint": region}
        s3_client.create_bucket(**create_args)
        return {
            "status": "Bucket created successfully",
            "bucket_name": bucket_name,
            "region": region
        }
    except Exception as e:
        return {
            "status": f"Error: {str(e)}",
            "bucket_name": bucket_name,
            "region": region
        }

# ---------- TOOL 3: DELETE BUCKET ----------
class DeleteBucketInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None, description="AWS Access Key ID")
    aws_secret_access_key: Optional[str] = Field(None, description="AWS Secret Access Key")
    bucket_name: str = Field(..., description="Name of the S3 bucket to delete")

@tool(args_schema=DeleteBucketInput)
def delete_s3_bucket(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    bucket_name: str
) -> dict:
    """Delete an S3 bucket and its contents."""
    s3 = boto3.resource(
        "s3",
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    bucket = s3.Bucket(bucket_name)
    try:
        # Delete all objects and versions
        bucket.objects.all().delete()
        bucket.object_versions.all().delete()
        bucket.delete()
        return {
            "status": "Bucket and all contents deleted successfully",
            "bucket_name": bucket_name
        }
    except Exception as e:
        return {
            "status": f"Error: {str(e)}",
            "bucket_name": bucket_name
        }

# ---------- TOOL 4: CREATE IAM USER ----------
class CreateIAMUserInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None, description="AWS Access Key ID")
    aws_secret_access_key: Optional[str] = Field(None, description="AWS Secret Access Key")
    user_name: str = Field(..., description="Name for the new IAM user")

@tool(args_schema=CreateIAMUserInput)
def create_iam_user(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    user_name: str
) -> dict:
    """Create an IAM user."""
    client = boto3.client(
        'iam',
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    try:
        response = client.create_user(UserName=user_name)
        return {
            "status": "User created successfully",
            "user_arn": response['User']['Arn'],
            "user_name": user_name
        }
    except Exception as e:
        return {
            "status": f"Error: {str(e)}",
            "user_name": user_name
        }

# ---------- TOOL 5: DELETE IAM USER ----------
class DeleteIAMUserInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None, description="AWS Access Key ID")
    aws_secret_access_key: Optional[str] = Field(None, description="AWS Secret Access Key")
    user_name: str = Field(..., description="Name of the IAM user to delete")

@tool(args_schema=DeleteIAMUserInput)
def delete_iam_user(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    user_name: str
) -> dict:
    """Delete an IAM user."""
    client = boto3.client(
        'iam',
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    try:
        client.delete_user(UserName=user_name)
        return {
            "status": "IAM user deleted successfully",
            "user_name": user_name
        }
    except Exception as e:
        return {
            "status": f"Error: {str(e)}",
            "user_name": user_name
        }

# ---------- TOOLS LIST ----------
TOOLS = [list_s3_buckets, create_s3_bucket, delete_s3_bucket, create_iam_user, delete_iam_user]
# TOOLS = get_all_aws_tools()
TOOLS_BY_NAME = {t.name: t for t in TOOLS}

# ---------- KEYWORD-BASED TOOL MAPPING ----------
def map_request_to_tool(user_input: str) -> Optional[str]:
    """Map user input to appropriate tool using keyword matching"""
    user_input_lower = user_input.lower()
    
    # S3 Operations
    if any(keyword in user_input_lower for keyword in ["list", "show", "get"]) and "bucket" in user_input_lower:
        return "list_s3_buckets"
    elif any(keyword in user_input_lower for keyword in ["create", "make", "new"]) and "bucket" in user_input_lower:
        return "create_s3_bucket"
    elif any(keyword in user_input_lower for keyword in ["delete", "remove", "destroy"]) and "bucket" in user_input_lower:
        return "delete_s3_bucket"
    
    # IAM Operations
    elif any(keyword in user_input_lower for keyword in ["create", "make", "new"]) and any(keyword in user_input_lower for keyword in ["user", "iam"]):
        return "create_iam_user"
    elif any(keyword in user_input_lower for keyword in ["delete", "remove", "destroy"]) and any(keyword in user_input_lower for keyword in ["user", "iam"]):
        return "delete_iam_user"
    
    return None

# ---------- MAIN FUNCTIONS ----------
def get_tool_info_simple(user_prompt: str) -> Optional[Dict]:
    """Get tool information using simple keyword matching"""
    tool_name = map_request_to_tool(user_prompt)
    
    if not tool_name:
        return None
    
    tool = TOOLS_BY_NAME.get(tool_name)
    if not tool:
        return None
    
    # Extract parameter information
    parameters = []
    for field_name, field_info in tool.args_schema.model_fields.items():
        param_type = "str"  # Default to string
        if hasattr(field_info.annotation, '__name__'):
            param_type = field_info.annotation.__name__
        elif str(field_info.annotation).startswith('typing.Union'):
            param_type = "str"  # Handle Optional types
        
        param_info = {
            "name": field_name,
            "type": param_type,
            "description": field_info.description or "",
            "required": field_info.is_required(),
            "default": field_info.default if field_info.default is not None else ""
        }
        parameters.append(param_info)
    
    return {
        "tool_name": tool_name,
        "tool_description": tool.__doc__ or "",
        "parameters": parameters
    }

def execute_tool_with_params(tool_name: str, parameters: Dict) -> str:
    """Execute a tool with the provided parameters"""
    tool = TOOLS_BY_NAME.get(tool_name)
    if not tool:
        return f"Tool {tool_name} not found"
    
    try:
        result = tool.invoke(parameters)
        return str(result)
    except Exception as e:
        return f"Error executing {tool_name}: {str(e)}"

# ---------- AVAILABLE OPERATIONS ----------
def get_available_operations() -> List[str]:
    """Return list of available operations for user reference"""
    return [
        "List S3 buckets - Show all S3 buckets in your account",
        "Create S3 bucket - Create a new S3 bucket",
        "Delete S3 bucket - Delete an existing S3 bucket",
        "Create IAM user - Create a new IAM user",
        "Delete IAM user - Delete an existing IAM user",
        "Create EC2 instance - Create a new EC2 instance",
    ]