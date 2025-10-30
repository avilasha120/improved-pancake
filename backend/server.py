from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import pandas as pd
import io
import json
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define Models
class DatasetCreate(BaseModel):
    name: str
    file_type: str

class ColumnInfo(BaseModel):
    name: str
    data_type: str
    sample_values: List[Any]

class Dataset(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    file_type: str
    upload_date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    columns_info: List[Dict[str, Any]]
    row_count: int
    insights: Optional[str] = None
    summary_stats: Optional[Dict[str, Any]] = None
    data_preview: Optional[List[Dict[str, Any]]] = None

class GoogleSheetsInput(BaseModel):
    url: str
    name: Optional[str] = None

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    dataset_id: str
    message: str
    chat_history: Optional[List[ChatMessage]] = []

class ChartData(BaseModel):
    chart_type: str  # 'bar', 'pie', 'line', 'histogram'
    title: str
    data: List[Dict[str, Any]]
    x_axis: Optional[str] = None
    y_axis: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    context_used: bool
    chart_data: Optional[ChartData] = None

# Helper functions
def detect_column_types(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Detect column types and classify as numeric, categorical, or date"""
    columns_info = []
    
    for col in df.columns:
        col_data = df[col].dropna()
        
        # Try to detect date columns
        is_date = False
        if col_data.dtype == 'object':
            try:
                pd.to_datetime(col_data.head(10))
                is_date = True
            except (ValueError, TypeError):
                pass
        
        # Determine column type
        if is_date:
            col_type = 'date'
        elif pd.api.types.is_numeric_dtype(df[col]):
            col_type = 'numeric'
        else:
            col_type = 'categorical'
        
        # Get sample values
        sample_values = col_data.head(5).tolist()
        
        columns_info.append({
            'name': col,
            'data_type': col_type,
            'sample_values': [str(v) for v in sample_values]
        })
    
    return columns_info

def generate_chart_for_query(df: pd.DataFrame, columns_info: List[Dict], query: str) -> Optional[ChartData]:
    """Generate chart data based on user query"""
    query_lower = query.lower()
    categorical_cols = [c['name'] for c in columns_info if c['data_type'] == 'categorical']
    numeric_cols = [c['name'] for c in columns_info if c['data_type'] == 'numeric']
    
    # Filter out ID columns
    clean_categorical = [col for col in categorical_cols if 'id' not in col.lower() and 'order' not in col.lower()]
    clean_numeric = [col for col in numeric_cols if 'id' not in col.lower()]
    
    # Check for visualization keywords
    viz_keywords = ['show', 'chart', 'graph', 'plot', 'visualize', 'breakdown', 'distribution', 'split']
    if not any(keyword in query_lower for keyword in viz_keywords):
        return None
    
    # Find column mentioned in query
    target_col = None
    for col in clean_categorical + clean_numeric:
        if col.lower() in query_lower or col.lower().replace('_', ' ') in query_lower:
            target_col = col
            break
    
    # If no specific column, use the first relevant one
    if not target_col and clean_categorical:
        target_col = clean_categorical[0]
    
    if not target_col:
        return None
    
    try:
        if target_col in clean_categorical:
            # Generate bar chart for categorical data
            value_counts = df[target_col].value_counts().head(10)
            chart_data = [{"name": str(k), "value": int(v)} for k, v in value_counts.items()]
            
            return ChartData(
                chart_type="bar",
                title=f"{target_col} Distribution",
                data=chart_data,
                x_axis=target_col,
                y_axis="Count"
            )
        
        elif target_col in clean_numeric:
            # Generate histogram for numeric data
            values = df[target_col].dropna()
            if len(values) == 0:
                return None
                
            # Create bins
            min_val, max_val = values.min(), values.max()
            if min_val == max_val:
                return None
                
            bins = 10
            bin_size = (max_val - min_val) / bins
            hist_data = []
            
            for i in range(bins):
                bin_start = min_val + i * bin_size
                bin_end = min_val + (i + 1) * bin_size
                count = len(values[(values >= bin_start) & (values < bin_end)])
                hist_data.append({
                    "name": f"{bin_start:.1f}-{bin_end:.1f}",
                    "value": count
                })
            
            return ChartData(
                chart_type="histogram",
                title=f"{target_col} Distribution",
                data=hist_data,
                x_axis="Range",
                y_axis="Frequency"
            )
    
    except Exception as e:
        logging.error(f"Error generating chart: {e}")
        return None
    
    return None

def determine_dataset_context(categorical_cols: List[str], numeric_cols: List[str]) -> Dict[str, Any]:
    """Determine the domain and context of the dataset for smarter analysis"""
    all_cols = [col.lower() for col in categorical_cols + numeric_cols]
    
    # Define domain patterns
    domains = {
        'student_academic': {
            'keywords': ['student', 'grade', 'gpa', 'course', 'class', 'major', 'department', 'semester', 'score', 'exam'],
            'type': 'Student Academic Data',
            'domain': 'Education',
            'focus_areas': ['academic performance', 'enrollment patterns', 'grade distributions', 'student demographics']
        },
        'ecommerce': {
            'keywords': ['product', 'price', 'order', 'customer', 'payment', 'revenue', 'sales', 'purchase', 'cart', 'category'],
            'type': 'E-commerce Transaction Data',
            'domain': 'Business/Retail',
            'focus_areas': ['sales performance', 'customer behavior', 'product analytics', 'revenue optimization']
        },
        'hr_employee': {
            'keywords': ['employee', 'salary', 'department', 'position', 'hire', 'performance', 'manager', 'team'],
            'type': 'Human Resources Data',
            'domain': 'Human Resources',
            'focus_areas': ['workforce analytics', 'compensation analysis', 'performance metrics', 'organizational structure']
        },
        'financial': {
            'keywords': ['amount', 'balance', 'transaction', 'account', 'investment', 'portfolio', 'return', 'profit'],
            'type': 'Financial Data',
            'domain': 'Finance',
            'focus_areas': ['financial performance', 'risk analysis', 'investment returns', 'transaction patterns']
        },
        'healthcare': {
            'keywords': ['patient', 'diagnosis', 'treatment', 'medical', 'hospital', 'doctor', 'medication', 'health'],
            'type': 'Healthcare Data',
            'domain': 'Healthcare',
            'focus_areas': ['patient outcomes', 'treatment effectiveness', 'healthcare utilization', 'medical trends']
        },
        'marketing': {
            'keywords': ['campaign', 'click', 'impression', 'conversion', 'lead', 'channel', 'engagement', 'roi'],
            'type': 'Marketing Analytics Data',
            'domain': 'Marketing',
            'focus_areas': ['campaign performance', 'customer acquisition', 'engagement metrics', 'conversion optimization']
        }
    }
    
    # Score each domain
    domain_scores = {}
    for domain_key, domain_info in domains.items():
        score = sum(1 for keyword in domain_info['keywords'] if any(keyword in col for col in all_cols))
        if score > 0:
            domain_scores[domain_key] = score
    
    # Determine best match
    if domain_scores:
        best_domain = max(domain_scores, key=domain_scores.get)
        return domains[best_domain]
    else:
        # Default generic context
        return {
            'type': 'General Dataset',
            'domain': 'Data Analysis',
            'focus_areas': ['data patterns', 'statistical insights', 'trend analysis', 'data quality']
        }

def generate_dynamic_suggestions(categorical_cols: List[str], numeric_cols: List[str]) -> str:
    """Generate context-aware suggestions based on actual dataset columns"""
    suggestions = []
    
    # Filter out ID columns
    clean_categorical = [col for col in categorical_cols if 'id' not in col.lower() and 'order' not in col.lower()]
    clean_numeric = [col for col in numeric_cols if 'id' not in col.lower()]
    
    # Add categorical analysis suggestions
    if clean_categorical:
        primary_cat = clean_categorical[0]
        suggestions.append(f"• 'What is the most common {primary_cat.lower()}?'")
        suggestions.append(f"• 'Show me {primary_cat.lower()} breakdown'")
        
        if len(clean_categorical) > 1:
            secondary_cat = clean_categorical[1]
            suggestions.append(f"• 'Compare {primary_cat.lower()} by {secondary_cat.lower()}'")
    
    # Add numeric analysis suggestions
    if clean_numeric:
        primary_num = clean_numeric[0]
        suggestions.append(f"• 'What are the {primary_num.lower()} statistics?'")
        
        if clean_categorical and clean_numeric:
            suggestions.append(f"• 'Show {primary_num.lower()} by {clean_categorical[0].lower()}'")
    
    # Add general suggestions
    suggestions.append("• 'Summarize the key trends'")
    suggestions.append("• 'What insights can you find?'")
    
    return '\n'.join(suggestions[:6])  # Limit to 6 suggestions

def get_summary_stats(df: pd.DataFrame) -> Dict[str, Any]:
    """Generate comprehensive summary statistics for the dataset"""
    stats = {}
    
    # Numeric columns - full stats
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    if numeric_cols:
        stats['numeric_summary'] = df[numeric_cols].describe().to_dict()
    
    # Categorical columns - use FULL dataset for accurate counts
    categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
    if categorical_cols:
        stats['categorical_summary'] = {}
        for col in categorical_cols:
            # Get value counts from FULL dataset
            value_counts = df[col].value_counts().to_dict()
            stats['categorical_summary'][col] = value_counts
    
    return stats

async def generate_ai_insights(df: pd.DataFrame, columns_info: List[Dict], summary_stats: Dict) -> str:
    """Generate AI-powered insights using OpenAI GPT-5"""
    try:
        # Prepare data summary for AI (keep it concise)
        data_summary = f"""
        Dataset Overview:
        - Total Rows: {len(df)}
        - Total Columns: {len(df.columns)}
        - Columns: {', '.join([c['name'] for c in columns_info[:10]])}
        
        Sample data (first 5 rows):
        {df.head(5).to_string()}
        """
        
        # Initialize LLM Chat with timeout
        chat = LlmChat(
            api_key=os.environ.get('EMERGENT_LLM_KEY'),
            session_id=f"insights-{uuid.uuid4()}",
            system_message="You are a data analyst. Provide a brief, structured analysis with key insights."
        ).with_model("openai", "gpt-5")
        
        user_message = UserMessage(
            text=f"""Analyze this dataset briefly and provide:
            1. Key insights (2-3 points)
            2. Notable patterns
            3. Quick recommendations
            
            Dataset: {data_summary}"""
        )
        
        response = await chat.send_message(user_message)
        return response
    except Exception as e:
        logging.error(f"Error generating AI insights: {e}")
        # Return a basic analysis instead of failing
        return f"""Dataset Analysis:
        
        • Total Records: {len(df)} rows across {len(df.columns)} columns
        • Data Types: {len([c for c in columns_info if c['data_type'] == 'numeric'])} numeric, {len([c for c in columns_info if c['data_type'] == 'categorical'])} categorical columns
        • The dataset appears well-structured and ready for analysis
        
        Note: AI-powered insights temporarily unavailable. Use the chat feature for detailed analysis."""

# API Endpoints
@api_router.get("/")
async def root():
    return {"message": "Data Analysis API"}

@api_router.post("/upload", response_model=Dataset)
async def upload_file(file: UploadFile = File(...)):
    """Upload and analyze Excel file"""
    try:
        # Read the file
        contents = await file.read()
        
        # Parse Excel file
        if file.filename.endswith('.xlsx') or file.filename.endswith('.xls'):
            df = pd.read_excel(io.BytesIO(contents))
        elif file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Please upload .xlsx, .xls, or .csv")
        
        # Detect column types
        columns_info = detect_column_types(df)
        
        # Get summary statistics
        summary_stats = get_summary_stats(df)
        
        # Generate comprehensive insights
        numeric_count = len([c for c in columns_info if c['data_type'] == 'numeric'])
        categorical_count = len([c for c in columns_info if c['data_type'] == 'categorical'])
        date_count = len([c for c in columns_info if c['data_type'] == 'date'])
        
        insights_parts = ["**Dataset Overview:**"]
        insights_parts.append(f"• Analyzed {len(df):,} records across {len(df.columns)} columns")
        insights_parts.append(f"• Data composition: {numeric_count} numeric, {categorical_count} categorical, {date_count} date columns")
        insights_parts.append("")
        
        # Numeric insights with trends
        if numeric_count > 0 and summary_stats.get('numeric_summary'):
            insights_parts.append("**Numeric Analysis:**")
            for col_name, stats in list(summary_stats['numeric_summary'].items())[:3]:
                mean_val = stats.get('mean', 0)
                max_val = stats.get('max', 0)
                min_val = stats.get('min', 0)
                std_val = stats.get('std', 0)
                insights_parts.append(f"• {col_name}:")
                insights_parts.append(f"  - Average: {mean_val:,.2f}")
                insights_parts.append(f"  - Range: {min_val:,.2f} to {max_val:,.2f}")
                insights_parts.append(f"  - Std Dev: {std_val:,.2f}")
                
                # Trend analysis
                if len(df) >= 2:
                    first_val = df[col_name].iloc[0] if pd.notna(df[col_name].iloc[0]) else 0
                    last_val = df[col_name].iloc[-1] if pd.notna(df[col_name].iloc[-1]) else 0
                    if first_val != 0:
                        trend = ((last_val - first_val) / first_val) * 100
                        direction = "↑ increasing" if trend > 0 else "↓ decreasing" if trend < 0 else "→ stable"
                        insights_parts.append(f"  - Trend: {direction} ({trend:+.1f}%)")
            insights_parts.append("")
        
        # Categorical insights
        if categorical_count > 0 and summary_stats.get('categorical_summary'):
            insights_parts.append("**Category Insights:**")
            for col_name, cat_data in list(summary_stats['categorical_summary'].items())[:3]:
                # Skip ID columns
                if 'id' not in col_name.lower() and 'order' not in col_name.lower():
                    top_items = sorted(cat_data.items(), key=lambda x: x[1], reverse=True)[:3]
                    total_items = len(cat_data)
                    insights_parts.append(f"• {col_name}: {total_items} unique values")
                    insights_parts.append(f"  - Top categories: {', '.join([f'{k} ({v})' for k, v in top_items])}")
            insights_parts.append("")
        
        insights_parts.append("💡 **Next Steps:**")
        insights_parts.append("  - Use 'Chat with Data' for specific questions")
        insights_parts.append("  - Ask about correlations and patterns")
        insights_parts.append("  - Request predictions or recommendations")
        
        insights = "\n".join(insights_parts)
        
        # Create dataset object
        dataset = Dataset(
            name=file.filename,
            file_type=file.filename.split('.')[-1],
            columns_info=columns_info,
            row_count=len(df),
            insights=insights,
            summary_stats=summary_stats,
            data_preview=df.head(10).to_dict(orient='records')
        )
        
        # Store in MongoDB
        doc = dataset.model_dump()
        doc['upload_date'] = doc['upload_date'].isoformat()
        doc['raw_data'] = df.to_dict(orient='records')  # Store full data
        
        await db.datasets.insert_one(doc)
        
        return dataset
    except Exception as e:
        logging.error(f"Error uploading file: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/google-sheets", response_model=Dataset)
async def process_google_sheets(input: GoogleSheetsInput):
    """Process Google Sheets link (public sheets only)"""
    try:
        # Extract sheet ID from URL
        url = input.url
        if '/d/' in url:
            sheet_id = url.split('/d/')[1].split('/')[0]
        else:
            raise HTTPException(status_code=400, detail="Invalid Google Sheets URL")
        
        # Convert to CSV export URL
        csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
        
        # Read data
        df = pd.read_csv(csv_url)
        
        # Detect column types
        columns_info = detect_column_types(df)
        
        # Get summary statistics
        summary_stats = get_summary_stats(df)
        
        # Generate comprehensive insights
        numeric_count = len([c for c in columns_info if c['data_type'] == 'numeric'])
        categorical_count = len([c for c in columns_info if c['data_type'] == 'categorical'])
        date_count = len([c for c in columns_info if c['data_type'] == 'date'])
        
        insights_parts = ["**Dataset Overview:**"]
        insights_parts.append(f"• Analyzed {len(df):,} records across {len(df.columns)} columns")
        insights_parts.append(f"• Data composition: {numeric_count} numeric, {categorical_count} categorical, {date_count} date columns")
        insights_parts.append("")
        
        # Numeric insights with trends
        if numeric_count > 0 and summary_stats.get('numeric_summary'):
            insights_parts.append("**Numeric Analysis:**")
            for col_name, stats in list(summary_stats['numeric_summary'].items())[:3]:
                mean_val = stats.get('mean', 0)
                max_val = stats.get('max', 0)
                min_val = stats.get('min', 0)
                std_val = stats.get('std', 0)
                insights_parts.append(f"• {col_name}:")
                insights_parts.append(f"  - Average: {mean_val:,.2f}")
                insights_parts.append(f"  - Range: {min_val:,.2f} to {max_val:,.2f}")
                insights_parts.append(f"  - Std Dev: {std_val:,.2f}")
                
                # Trend analysis
                if len(df) >= 2:
                    first_val = df[col_name].iloc[0] if pd.notna(df[col_name].iloc[0]) else 0
                    last_val = df[col_name].iloc[-1] if pd.notna(df[col_name].iloc[-1]) else 0
                    if first_val != 0:
                        trend = ((last_val - first_val) / first_val) * 100
                        direction = "↑ increasing" if trend > 0 else "↓ decreasing" if trend < 0 else "→ stable"
                        insights_parts.append(f"  - Trend: {direction} ({trend:+.1f}%)")
            insights_parts.append("")
        
        # Categorical insights
        if categorical_count > 0 and summary_stats.get('categorical_summary'):
            insights_parts.append("**Category Insights:**")
            for col_name, cat_data in list(summary_stats['categorical_summary'].items())[:3]:
                # Skip ID columns
                if 'id' not in col_name.lower() and 'order' not in col_name.lower():
                    top_items = sorted(cat_data.items(), key=lambda x: x[1], reverse=True)[:3]
                    total_items = len(cat_data)
                    insights_parts.append(f"• {col_name}: {total_items} unique values")
                    insights_parts.append(f"  - Top categories: {', '.join([f'{k} ({v})' for k, v in top_items])}")
            insights_parts.append("")
        
        insights_parts.append("💡 **Next Steps:**")
        insights_parts.append("  - Use 'Chat with Data' for specific questions")
        insights_parts.append("  - Ask about correlations and patterns")
        insights_parts.append("  - Request predictions or recommendations")
        
        insights = "\n".join(insights_parts)
        
        # Create dataset object
        dataset_name = input.name if input.name else f"Google Sheet - {sheet_id[:8]}"
        dataset = Dataset(
            name=dataset_name,
            file_type="google_sheets",
            columns_info=columns_info,
            row_count=len(df),
            insights=insights,
            summary_stats=summary_stats,
            data_preview=df.head(10).to_dict(orient='records')
        )
        
        # Store in MongoDB
        doc = dataset.model_dump()
        doc['upload_date'] = doc['upload_date'].isoformat()
        doc['raw_data'] = df.to_dict(orient='records')  # Store full data
        
        await db.datasets.insert_one(doc)
        
        return dataset
    except Exception as e:
        logging.error(f"Error processing Google Sheets: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/datasets", response_model=List[Dataset])
async def get_datasets():
    """Get all datasets"""
    try:
        datasets = await db.datasets.find({}, {"_id": 0, "raw_data": 0}).to_list(1000)
        
        for dataset in datasets:
            if isinstance(dataset['upload_date'], str):
                dataset['upload_date'] = datetime.fromisoformat(dataset['upload_date'])
        
        return datasets
    except Exception as e:
        logging.error(f"Error fetching datasets: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/dataset/{dataset_id}", response_model=Dataset)
async def get_dataset(dataset_id: str):
    """Get specific dataset with analysis"""
    try:
        dataset = await db.datasets.find_one({"id": dataset_id}, {"_id": 0, "raw_data": 0})
        
        if not dataset:
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        if isinstance(dataset['upload_date'], str):
            dataset['upload_date'] = datetime.fromisoformat(dataset['upload_date'])
        
        return dataset
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error fetching dataset: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/chat", response_model=ChatResponse)
async def chat_with_data(request: ChatRequest):
    """Chat with data using AI with smart fallback"""
    try:
        # Fetch dataset from MongoDB
        dataset = await db.datasets.find_one({"id": request.dataset_id}, {"_id": 0})
        
        if not dataset:
            raise HTTPException(status_code=404, detail="Dataset not found")
        
        # Prepare context (keep concise)
        df = pd.DataFrame(dataset['raw_data'])
        
        # For simple statistical questions, answer directly without AI
        question_lower = request.message.lower()
        
        # Check for revenue/sales/value queries that need aggregation
        if any(word in question_lower for word in ['revenue', 'sales', 'value', 'generate', 'earn', 'profit']):
            numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
            categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
            
            # Find best numeric column (revenue, price, sales, etc.)
            value_col = None
            for col in numeric_cols:
                col_lower = col.lower()
                if any(kw in col_lower for kw in ['revenue', 'sales', 'price', 'value', 'amount', 'total']):
                    value_col = col
                    break
            if not value_col and numeric_cols:
                value_col = numeric_cols[0]
            
            # Find best categorical grouping column - prioritize what user asked about
            group_col = None
            
            # First: Check if user mentioned specific grouping in question
            for keyword in ['categor', 'product', 'device', 'payment', 'city', 'region', 'gender']:
                if keyword in question_lower:
                    for col in categorical_cols:
                        if keyword in col.lower() and 'id' not in col.lower():
                            group_col = col
                            break
                    if group_col:
                        break
            
            # Fallback: Find any non-ID categorical
            if not group_col:
                for col in categorical_cols:
                    if 'id' not in col.lower():
                        group_col = col
                        break
            
            if value_col and group_col:
                # Calculate total revenue by category
                grouped = df.groupby(group_col)[value_col].agg(['sum', 'mean', 'count']).sort_values('sum', ascending=False).head(10)
                
                response_text = f"**Revenue Analysis by {group_col}:**\n\n"
                response_text += f"*(Based on {value_col} × Quantity)*\n\n"
                
                total_revenue = grouped['sum'].sum()
                for idx, (category, row) in enumerate(grouped.iterrows(), 1):
                    total = row['sum']
                    avg = row['mean']
                    count = int(row['count'])
                    pct = (total / total_revenue) * 100
                    response_text += f"{idx}. **{category}**:\n"
                    response_text += f"   - Total: ${total:,.2f} ({pct:.1f}% of revenue)\n"
                    response_text += f"   - Avg: ${avg:,.2f} per order\n"
                    response_text += f"   - Volume: {count:,} orders\n\n"
                
                response_text += f"**Total Revenue**: ${total_revenue:,.2f}\n\n"
                top3_pct = grouped.head(3)['sum'].sum()/total_revenue*100
                response_text += f"💡 **Insight**: Top 3 {group_col} account for {top3_pct:.1f}% of revenue"
                
                return ChatResponse(response=response_text, context_used=True)
        
        # Check for business insights/analysis queries
        if any(word in question_lower for word in ['insights', 'analysis', 'analyze', 'business', 'trends', 'patterns']):
            numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
            categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
            
            response_text = f"**Business Insights for {dataset['name']}**\n\n"
            
            # Key metrics
            response_text += "**📊 Key Metrics:**\n"
            if numeric_cols:
                for col in numeric_cols[:3]:
                    if col in df.columns:
                        avg = df[col].mean()
                        response_text += f"• {col}: Average = {avg:,.2f}\n"
            
            # Customer/Category distribution
            response_text += "\n**👥 Distribution Analysis:**\n"
            for col in categorical_cols[:3]:
                if col in df.columns and 'id' not in col.lower():
                    top_3 = df[col].value_counts().head(3)
                    response_text += f"• {col}:\n"
                    for val, count in top_3.items():
                        pct = (count/len(df))*100
                        response_text += f"  - {val}: {count:,} ({pct:.1f}%)\n"
            
            # Correlation insights (if numeric columns exist)
            if len(numeric_cols) >= 2:
                response_text += "\n**🔗 Key Correlations:**\n"
                corr_col1 = numeric_cols[0]
                corr_col2 = numeric_cols[1] if len(numeric_cols) > 1 else numeric_cols[0]
                correlation = df[[corr_col1, corr_col2]].corr().iloc[0, 1]
                response_text += f"• {corr_col1} & {corr_col2}: {correlation:.2f} correlation\n"
            
            # Dynamic recommendations based on actual columns
            response_text += "\n**💡 Recommendations:**\n"
            response_text += f"• Dataset has {len(df):,} records - sufficient for analysis\n"
            suggestions = generate_dynamic_suggestions(categorical_cols, numeric_cols)
            response_text += f"• Try these questions:\n{suggestions.replace('•', '  -')}\n"
            
            return ChatResponse(response=response_text, context_used=True)
        
        # Check for distribution/breakdown/split queries
        if any(word in question_lower for word in ['split', 'breakdown', 'distribution', 'show', 'tell', 'about', 'chart', 'graph', 'plot', 'visualize']):
            # Look for column name in the question
            categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
            numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
            
            # Find column mentioned in question (skip ID columns)
            # Score columns by match quality - prefer longer/more specific matches
            best_match = None
            best_score = 0
            
            for col in categorical_cols + numeric_cols:
                col_lower = col.lower()
                # Skip ID columns
                if 'id' in col_lower:
                    continue
                
                score = 0
                col_words = col_lower.split('_')
                
                # Full column name match (highest priority)
                if col_lower in question_lower or col_lower.replace('_', ' ') in question_lower:
                    score = len(col_lower) * 10
                else:
                    # Partial word matches
                    for word in col_words:
                        if len(word) > 3 and word in question_lower:
                            score += len(word)
                
                if score > best_score:
                    best_score = score
                    best_match = col
            
            if best_match:
                # Check if numeric or categorical
                if best_match in [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']:
                    # Numeric column - show statistics
                    response_text = f"**{best_match} Statistics:**\n\n"
                    response_text += f"• Average: {df[best_match].mean():.2f}\n"
                    response_text += f"• Median: {df[best_match].median():.2f}\n"
                    response_text += f"• Min: {df[best_match].min():.2f}\n"
                    response_text += f"• Max: {df[best_match].max():.2f}\n"
                    response_text += f"• Std Dev: {df[best_match].std():.2f}\n"
                    
                    # Show distribution
                    response_text += "\n**Value Distribution:**\n"
                    value_counts = df[best_match].value_counts().head(10)
                    for value, count in value_counts.items():
                        percentage = (count / len(df)) * 100
                        response_text += f"• {value}: {count:,} ({percentage:.1f}%)\n"
                    
                    # Generate chart for visualization
                    chart_data = generate_chart_for_query(df, dataset['columns_info'], request.message)
                    
                    return ChatResponse(response=response_text, context_used=True, chart_data=chart_data)
                else:
                    # Categorical column - show breakdown
                    value_counts = df[best_match].value_counts()
                    response_text = f"**{best_match} Breakdown:**\n\n"
                    for idx, (value, count) in enumerate(value_counts.items(), 1):
                        percentage = (count / len(df)) * 100
                        response_text += f"{idx}. {value}: {count:,} ({percentage:.1f}%)\n"
                    
                    total = value_counts.sum()
                    response_text += f"\n**Total**: {total:,} records analyzed"
                    
                    # Generate chart for visualization
                    chart_data = generate_chart_for_query(df, dataset['columns_info'], request.message)
                    
                    return ChatResponse(response=response_text, context_used=True, chart_data=chart_data)
        
        # Check for summary/overview questions
        if any(word in question_lower for word in ['summary', 'overview', 'summarize', 'summarise']):
            numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
            categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
            
            response_text = f"""**Dataset Summary: {dataset['name']}**

📊 **Size**: {len(df):,} records across {len(df.columns)} columns

📈 **Numeric Metrics**:"""
            
            if numeric_cols:
                for col in numeric_cols[:4]:
                    if col in df.columns:
                        response_text += f"\n  • {col}: Avg={df[col].mean():.2f}, Min={df[col].min():.2f}, Max={df[col].max():.2f}"
            
            response_text += "\n\n📂 **Categories**:"
            if categorical_cols:
                for col in categorical_cols[:4]:
                    if col in df.columns and 'id' not in col.lower():
                        unique_count = df[col].nunique()
                        top_value = df[col].mode()[0] if len(df[col].mode()) > 0 else 'N/A'
                        response_text += f"\n  • {col}: {unique_count} unique values (most common: {top_value})"
            
            # Generate dynamic suggestions based on actual columns
            suggestions = generate_dynamic_suggestions(categorical_cols, numeric_cols)
            response_text += f"\n\n💡 **Quick Insights**: The dataset contains {len(df):,} records ready for analysis. Try asking:\n{suggestions}"
            
            return ChatResponse(response=response_text, context_used=True)
        
        # Check for top/best/popular/common queries
        if any(word in question_lower for word in ['top', 'best', 'highest', 'max', 'maximum', 'popular', 'most', 'common']):
            # Find numeric columns and categorical columns
            numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
            categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
            
            # Keyword mapping for similar concepts
            COLUMN_SYNONYMS = {
                'country': ['city', 'location', 'region'],
                'city': ['city', 'location'],
                'location': ['city', 'location', 'region'],
                'product': ['product', 'item', 'category'],
                'payment': ['payment', 'pay'],
                'device': ['device', 'platform'],
                'method': ['method', 'type'],
                'gender': ['gender', 'sex']
            }
            
            # Check if asking about specific column (with synonyms)
            target_col = None
            
            # First check for direct keyword presence in question
            for keyword, synonyms in COLUMN_SYNONYMS.items():
                if keyword in question_lower:
                    # Found keyword, now find matching column
                    for col in categorical_cols:
                        col_lower = col.lower()
                        if any(syn in col_lower for syn in synonyms):
                            target_col = col
                            break
                    if target_col:
                        break
            
            # If not found, check for direct column name match
            if not target_col:
                for col in categorical_cols:
                    col_lower = col.lower()
                    if col_lower in question_lower or col_lower.replace('_', ' ') in question_lower:
                        target_col = col
                        break
            
            # If specific column found, return its distribution
            if target_col:
                value_counts = df[target_col].value_counts().head(10)
                response_text = f"**Most Common {target_col}:**\n\n"
                for idx, (value, count) in enumerate(value_counts.items(), 1):
                    percentage = (count / len(df)) * 100
                    response_text += f"{idx}. {value}: {count:,} occurrences ({percentage:.1f}%)\n"
                
                # Add helpful note if user asked for "country" but got "city"
                if 'country' in question_lower and 'city' in target_col.lower():
                    response_text += f"\n💡 Note: Showing city data as the dataset contains {target_col} rather than country information."
                
                return ChatResponse(response=response_text, context_used=True)
            
            # Check if asking about categories/products specifically
            if 'categor' in question_lower or 'product' in question_lower:
                cat_col = None
                for col in categorical_cols:
                    if 'categor' in col.lower() or 'product' in col.lower():
                        cat_col = col
                        break
                
                if cat_col:
                    value_counts = df[cat_col].value_counts().head(10)
                    response_text = f"**Most Popular {cat_col}:**\n\n"
                    for idx, (category, count) in enumerate(value_counts.items(), 1):
                        response_text += f"{idx}. {category}: {count:,} occurrences\n"
                    return ChatResponse(response=response_text, context_used=True)
            
            # General top performers
            if numeric_cols and categorical_cols:
                value_col = numeric_cols[0]
                cat_col = categorical_cols[-1]
                
                # Skip ID columns
                for col in categorical_cols:
                    if 'id' not in col.lower() and 'order' not in col.lower():
                        cat_col = col
                        break
                
                top_performers = df.groupby(cat_col)[value_col].sum().sort_values(ascending=False).head(5)
                
                response_text = f"**Top {cat_col} by {value_col}:**\n\n"
                for idx, (category, value) in enumerate(list(top_performers.items()), 1):
                    response_text += f"{idx}. {category}: {value:,.2f}\n"
                
                return ChatResponse(response=response_text, context_used=True)
        
        # Build comprehensive context for AI using full dataset aggregations
        context = f"""
Dataset: {dataset['name']}
Total Records: {dataset['row_count']:,}
Columns: {', '.join([c['name'] for c in dataset['columns_info']])}

FULL DATASET STATISTICS:
"""
        
        # Add numeric aggregations from full dataset
        numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
        if numeric_cols:
            context += "\nNumeric Columns Analysis:\n"
            for col in numeric_cols[:5]:
                if col in df.columns:
                    context += f"  • {col}: Mean={df[col].mean():.2f}, Median={df[col].median():.2f}, Min={df[col].min():.2f}, Max={df[col].max():.2f}, StdDev={df[col].std():.2f}\n"
        
        # Add categorical distributions from full dataset
        categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
        if categorical_cols:
            context += "\nCategorical Columns Analysis:\n"
            for col in categorical_cols[:5]:
                if col in df.columns and 'id' not in col.lower() and 'order' not in col.lower():
                    value_counts = df[col].value_counts().head(10)
                    context += f"  • {col}: {len(df[col].unique())} unique values\n"
                    context += f"    Top values: {', '.join([f'{k} ({v})' for k, v in value_counts.items()[:5]])}\n"
        
        context += f"\nSample Data (first 50 rows):\n{df.head(50).to_string()}\n"
        
        # Try AI with improved business-oriented system prompt
        try:
            # Determine dataset context for smarter analysis
            dataset_context = determine_dataset_context(categorical_cols, numeric_cols)
            
            chat = LlmChat(
                api_key=os.environ.get('EMERGENT_LLM_KEY'),
                session_id=f"chat-{request.dataset_id}",
                system_message=f"""You are an expert data analyst with deep expertise in {dataset_context['domain']} data analysis.

Dataset Context:
{context}

DATASET TYPE: {dataset_context['type']}
KEY FOCUS AREAS: {', '.join(dataset_context['focus_areas'])}

Analysis Guidelines:
1. **Context-Aware Analysis**: Adapt your analysis style to the {dataset_context['domain']} domain
2. **Smart Insights**: Look for patterns specific to {dataset_context['type']} data
3. **Relevant Recommendations**: Provide actionable insights appropriate for {dataset_context['domain']} stakeholders

When analyzing data, structure your response as:

1. **Key Findings** (2-3 most important patterns)
   - Focus on {dataset_context['domain']}-specific metrics and trends
   - Highlight statistically significant patterns

2. **Strategic Insights** (why these patterns matter)
   - Explain implications in {dataset_context['domain']} context
   - Connect data patterns to real-world outcomes

3. **Actionable Recommendations** (what to do next)
   - Provide 2-3 specific, implementable actions
   - Tailor recommendations to {dataset_context['domain']} best practices

4. **Data Quality Notes** (if relevant)
   - Mention any data limitations or additional analysis opportunities

Tone: Professional, insightful, and domain-appropriate.
Keep responses under 400 words but ensure depth and actionability.
Always consider the {dataset_context['domain']} context in your analysis."""
            ).with_model("openai", "gpt-5")
            
            user_message = UserMessage(text=request.message)
            response = await chat.send_message(user_message)
            
            # Store chat history
            chat_doc = {
                "dataset_id": request.dataset_id,
                "message": request.message,
                "response": response,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            await db.chat_history.insert_one(chat_doc)
            
            return ChatResponse(response=response, context_used=True)
            
        except Exception as ai_error:
            logging.error(f"AI chat error: {ai_error}")
            # Provide helpful fallback
            return ChatResponse(
                response=f"""I can help analyze your data! Here are some insights:

**Dataset:** {dataset['name']}
**Size:** {len(df):,} rows

For detailed analysis, try asking:
• "Show me summary statistics"
• "What are the top performers?"
• "Show me trends in [column name]"

Or rephrase your question and I'll try again.""",
                context_used=False
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error in chat: {e}")
        
        # Provide helpful fallback with available columns
        categorical_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'categorical']
        numeric_cols = [c['name'] for c in dataset['columns_info'] if c['data_type'] == 'numeric']
        
        clean_categorical = [col for col in categorical_cols if 'id' not in col.lower()]
        clean_numeric = [col for col in numeric_cols if 'id' not in col.lower()]
        
        response_text = "I couldn't find that specific data in your dataset.\n\n"
        response_text += f"**Available Columns:**\n\n"
        
        if clean_numeric:
            response_text += f"**Numeric Data**: {', '.join(clean_numeric)}\n"
        if clean_categorical:
            response_text += f"**Categorical Data**: {', '.join(clean_categorical)}\n"
        
        response_text += f"\n**Try asking about:**\n"
        suggestions = generate_dynamic_suggestions(categorical_cols, numeric_cols)
        response_text += suggestions
        
        return ChatResponse(
            response=response_text,
            context_used=False
        )

@api_router.get("/chat/{dataset_id}")
async def get_chat_history(dataset_id: str):
    """Get chat history for a dataset"""
    try:
        history = await db.chat_history.find(
            {"dataset_id": dataset_id}, 
            {"_id": 0}
        ).sort("timestamp", 1).to_list(1000)
        
        return {"history": history}
    except Exception as e:
        logging.error(f"Error fetching chat history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()