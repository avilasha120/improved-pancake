import requests
import sys
import io
import json
from datetime import datetime

class DataVizAPITester:
    def __init__(self, base_url="https://excelanalytics.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.dataset_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}" if endpoint else f"{self.api_url}/"
        headers = {}
        if not files:
            headers['Content-Type'] = 'application/json'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                if files:
                    response = requests.post(url, files=files, timeout=60)
                else:
                    response = requests.post(url, json=data, headers=headers, timeout=60)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    if isinstance(response_data, dict) and 'id' in response_data:
                        print(f"   Response contains ID: {response_data['id']}")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_detail = response.json()
                    print(f"   Error: {error_detail}")
                except:
                    print(f"   Error: {response.text}")
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def create_student_csv(self):
        """Create student CSV data for testing"""
        csv_data = """Student_Name,Grade,Class_Level,GPA,Department,Gender
John Smith,A,Freshman,3.8,Computer Science,Male
Sarah Johnson,B+,Sophomore,3.6,Biology,Female
Michael Brown,A-,Junior,3.7,Mathematics,Male
Emily Davis,B,Senior,3.4,Psychology,Female
David Wilson,A,Freshman,3.9,Engineering,Male
Jessica Miller,B-,Sophomore,3.2,English,Female
Christopher Lee,A+,Junior,4.0,Physics,Male
Amanda Taylor,B+,Senior,3.5,Chemistry,Female
Matthew Anderson,A-,Freshman,3.8,Computer Science,Male
Ashley Thomas,B,Sophomore,3.3,Biology,Female
Daniel Jackson,A,Junior,3.9,Mathematics,Male
Lauren White,B+,Senior,3.6,Psychology,Female
Ryan Harris,A-,Freshman,3.7,Engineering,Male
Megan Clark,B,Sophomore,3.4,English,Female
Kevin Lewis,A+,Junior,4.0,Physics,Male
Stephanie Walker,B-,Senior,3.1,Chemistry,Female
Brandon Hall,A,Freshman,3.8,Computer Science,Male
Nicole Allen,B+,Sophomore,3.5,Biology,Female
Justin Young,A-,Junior,3.7,Mathematics,Male
Samantha King,B,Senior,3.3,Psychology,Female"""
        
        return io.BytesIO(csv_data.encode('utf-8'))

    def test_root_endpoint(self):
        """Test root API endpoint"""
        success, response = self.run_test(
            "Root Endpoint",
            "GET",
            "",
            200
        )
        return success

    def test_file_upload(self):
        """Test file upload with student data"""
        csv_file = self.create_student_csv()
        files = {'file': ('student_test_data.csv', csv_file, 'text/csv')}
        
        success, response = self.run_test(
            "Student Data Upload",
            "POST",
            "upload",
            200,
            files=files
        )
        
        if success and 'id' in response:
            self.dataset_id = response['id']
            print(f"   Dataset ID stored: {self.dataset_id}")
            
            # Verify student-specific columns are detected
            columns = response.get('columns_info', [])
            student_columns = ['Student_Name', 'Grade', 'Class_Level', 'GPA', 'Department', 'Gender']
            detected_columns = [col['name'] for col in columns]
            
            print(f"   Detected columns: {detected_columns}")
            
            missing_columns = [col for col in student_columns if col not in detected_columns]
            if missing_columns:
                print(f"   ⚠️  Missing expected student columns: {missing_columns}")
            else:
                print(f"   ✅ All student columns detected correctly")
            
            # Check if insights mention academic terms vs business terms
            insights = response.get('insights', '')
            academic_terms = ['grade', 'gpa', 'student', 'class', 'department', 'academic']
            business_terms = ['revenue', 'sales', 'product', 'customer', 'payment', 'order']
            
            academic_found = sum(1 for term in academic_terms if term.lower() in insights.lower())
            business_found = sum(1 for term in business_terms if term.lower() in insights.lower())
            
            print(f"   Academic terms in insights: {academic_found}")
            print(f"   Business terms in insights: {business_found}")
            
            if business_found > 0:
                print(f"   ⚠️  WARNING: Business terms found in student data insights!")
            
            # Verify response structure
            required_fields = ['id', 'name', 'file_type', 'columns_info', 'row_count', 'insights']
            missing_fields = [field for field in required_fields if field not in response]
            if missing_fields:
                print(f"   ⚠️  Missing fields in response: {missing_fields}")
            else:
                print(f"   ✅ All required fields present")
                print(f"   Rows: {response.get('row_count')}, Columns: {len(response.get('columns_info', []))}")
        
        return success

    def test_google_sheets(self):
        """Test Google Sheets processing (using a public test sheet)"""
        # Using a public Google Sheets test URL
        test_sheet_url = "https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit"
        
        success, response = self.run_test(
            "Google Sheets Processing",
            "POST",
            "google-sheets",
            200,
            data={
                "url": test_sheet_url,
                "name": "Test Google Sheet"
            }
        )
        
        if success and 'id' in response:
            print(f"   Google Sheets Dataset ID: {response['id']}")
            if not self.dataset_id:  # Use this as backup dataset ID
                self.dataset_id = response['id']
        
        return success

    def test_get_datasets(self):
        """Test getting all datasets"""
        success, response = self.run_test(
            "Get All Datasets",
            "GET",
            "datasets",
            200
        )
        
        if success:
            if isinstance(response, list):
                print(f"   Found {len(response)} datasets")
                if len(response) > 0:
                    print(f"   First dataset: {response[0].get('name', 'Unknown')}")
            else:
                print(f"   ⚠️  Expected list, got {type(response)}")
        
        return success

    def test_get_specific_dataset(self):
        """Test getting a specific dataset"""
        if not self.dataset_id:
            print("   ⚠️  No dataset ID available, skipping test")
            return False
        
        success, response = self.run_test(
            "Get Specific Dataset",
            "GET",
            f"dataset/{self.dataset_id}",
            200
        )
        
        if success:
            required_fields = ['id', 'name', 'columns_info', 'insights']
            missing_fields = [field for field in required_fields if field not in response]
            if missing_fields:
                print(f"   ⚠️  Missing fields: {missing_fields}")
            else:
                print(f"   ✅ Dataset details complete")
        
        return success

    def test_chat_functionality(self):
        """Test chat with data"""
        if not self.dataset_id:
            print("   ⚠️  No dataset ID available, skipping test")
            return False
        
        success, response = self.run_test(
            "Chat with Data",
            "POST",
            "chat",
            200,
            data={
                "dataset_id": self.dataset_id,
                "message": "What are the top 3 categories by sales?",
                "chat_history": []
            }
        )
        
        if success:
            if 'response' in response:
                print(f"   ✅ AI Response received (length: {len(response['response'])})")
                print(f"   Response preview: {response['response'][:100]}...")
            else:
                print(f"   ⚠️  No 'response' field in chat response")
        
        return success

    def test_chat_history(self):
        """Test getting chat history"""
        if not self.dataset_id:
            print("   ⚠️  No dataset ID available, skipping test")
            return False
        
        success, response = self.run_test(
            "Get Chat History",
            "GET",
            f"chat/{self.dataset_id}",
            200
        )
        
        if success:
            if 'history' in response:
                print(f"   ✅ Chat history retrieved ({len(response['history'])} messages)")
            else:
                print(f"   ⚠️  No 'history' field in response")
        
        return success

def main():
    print("🚀 Starting DataViz API Testing...")
    print("=" * 50)
    
    tester = DataVizAPITester()
    
    # Run all tests
    tests = [
        tester.test_root_endpoint,
        tester.test_file_upload,
        tester.test_google_sheets,
        tester.test_get_datasets,
        tester.test_get_specific_dataset,
        tester.test_chat_functionality,
        tester.test_chat_history
    ]
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"❌ Test failed with exception: {str(e)}")
    
    # Print final results
    print("\n" + "=" * 50)
    print(f"📊 Final Results: {tester.tests_passed}/{tester.tests_run} tests passed")
    
    if tester.tests_passed == tester.tests_run:
        print("🎉 All tests passed!")
        return 0
    else:
        print(f"⚠️  {tester.tests_run - tester.tests_passed} tests failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())