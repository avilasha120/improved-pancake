import requests
import sys
import json

def test_basic_endpoints():
    """Test basic backend endpoints without AI functionality"""
    base_url = "https://excelanalytics.preview.emergentagent.com/api"
    
    print("🔍 Testing Basic Backend Endpoints...")
    print("=" * 50)
    
    # Test 1: Root endpoint
    print("\n1. Testing Root Endpoint...")
    try:
        response = requests.get(f"{base_url}/", timeout=10)
        if response.status_code == 200:
            print("✅ Root endpoint working")
            print(f"   Response: {response.json()}")
        else:
            print(f"❌ Root endpoint failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Root endpoint error: {str(e)}")
    
    # Test 2: Get datasets
    print("\n2. Testing Get Datasets...")
    try:
        response = requests.get(f"{base_url}/datasets", timeout=10)
        if response.status_code == 200:
            datasets = response.json()
            print(f"✅ Get datasets working - Found {len(datasets)} datasets")
            if datasets:
                print(f"   First dataset: {datasets[0].get('name', 'Unknown')}")
        else:
            print(f"❌ Get datasets failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Get datasets error: {str(e)}")
    
    # Test 3: Test file upload (this will likely fail due to AI)
    print("\n3. Testing File Upload (may fail due to AI issues)...")
    try:
        csv_data = """Name,Sales,Category
John,1500,Electronics
Jane,2300,Clothing
Bob,1800,Electronics"""
        
        files = {'file': ('test.csv', csv_data, 'text/csv')}
        response = requests.post(f"{base_url}/upload", files=files, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print("✅ File upload successful")
            print(f"   Dataset ID: {result.get('id')}")
            print(f"   Rows: {result.get('row_count')}")
            return result.get('id')
        else:
            print(f"❌ File upload failed: {response.status_code}")
            try:
                error = response.json()
                print(f"   Error: {error}")
            except:
                print(f"   Error: {response.text}")
    except Exception as e:
        print(f"❌ File upload error: {str(e)}")
    
    return None

if __name__ == "__main__":
    test_basic_endpoints()