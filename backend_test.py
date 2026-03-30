import requests
import sys
import time
import urllib.parse
from datetime import datetime

class RSJBackendTester:
    def __init__(self, base_url="https://07444074-b84d-4d26-9906-4063881ba405.preview.emergentagent.com"):
        self.base_url = base_url
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        if headers is None:
            headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=10)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {response_data}")
                    return True, response_data
                except:
                    print(f"   Response: {response.text[:200]}")
                    return True, response.text
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                self.failed_tests.append({
                    "test": name,
                    "expected": expected_status,
                    "actual": response.status_code,
                    "response": response.text[:200]
                })
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            self.failed_tests.append({
                "test": name,
                "error": str(e)
            })
            return False, {}

    def test_health_endpoint(self):
        """Test the health endpoint with ws_connections count"""
        success, data = self.run_test(
            "Health Endpoint with WS connections",
            "GET",
            "api/health",
            200
        )
        if success and isinstance(data, dict):
            if 'ws_connections' in data:
                print(f"   ✅ WS connections count: {data['ws_connections']}")
                return success, data
            else:
                print(f"   ❌ Missing ws_connections in response")
                return False, {}
        return success, data if success else {}

    def test_jobs_api(self):
        """Test jobs API endpoints"""
        print("\n📋 Testing Jobs API...")
        
        # Test GET /api/jobs
        success, jobs_data = self.run_test(
            "GET Jobs List",
            "GET", 
            "api/jobs",
            200
        )
        
        if not success:
            return False
            
        # Verify jobs data structure
        if isinstance(jobs_data, list) and len(jobs_data) > 0:
            job = jobs_data[0]
            if 'id' in job and 'name' in job and 'status' in job and 'steps' in job:
                print(f"   ✅ Found {len(jobs_data)} jobs with correct structure")
                job_id = job['id']
                
                # Test job advance
                encoded_job_id = urllib.parse.quote(job_id, safe='')
                advance_success, _ = self.run_test(
                    f"Advance Job {job_id}",
                    "POST",
                    f"api/jobs/{encoded_job_id}/advance",
                    200
                )
                
                # Test job reset  
                reset_success, _ = self.run_test(
                    f"Reset Job {job_id}",
                    "POST", 
                    f"api/jobs/{encoded_job_id}/reset",
                    200
                )
                
                # Test create new job
                create_success, _ = self.run_test(
                    "Create New Job",
                    "POST",
                    "api/jobs/create", 
                    200
                )
                
                return advance_success and reset_success and create_success
            else:
                print(f"   ❌ Jobs missing required fields")
                return False
        else:
            print(f"   ❌ No jobs found or invalid format")
            return False

    def test_terminal_exec_api(self):
        """Test terminal execution API with various commands"""
        print("\n💻 Testing Terminal Exec API...")
        
        commands_to_test = [
            ("status", ""),
            ("jobs", ""),
            ("logs", "5"),
            ("metrics", ""),
            ("help", ""),
            ("version", ""),
            ("ws-status", ""),
            ("advance", "JOB#01"),
            ("newjob", ""),
            ("echo", "test message")
        ]
        
        results = []
        for cmd, args in commands_to_test:
            success, data = self.run_test(
                f"Terminal Command: {cmd} {args}".strip(),
                "POST",
                "api/terminal/exec",
                200,
                {"command": cmd, "args": args}
            )
            
            if success and isinstance(data, dict) and 'output' in data:
                print(f"   ✅ Command output: {len(data['output'])} lines")
                results.append(True)
            else:
                print(f"   ❌ Invalid response format")
                results.append(False)
                
        return all(results)

    def test_logs_api(self):
        """Test logs API endpoints"""
        print("\n📝 Testing Logs API...")
        
        # Test GET logs
        get_success, logs_data = self.run_test(
            "GET Logs",
            "GET",
            "api/logs?limit=10",
            200
        )
        
        if not get_success:
            return False
            
        # Test POST new log entry
        test_log = {
            "level": "info",
            "source": "test",
            "message": f"Test log entry at {datetime.now().isoformat()}"
        }
        
        post_success, post_data = self.run_test(
            "POST New Log Entry",
            "POST",
            "api/logs",
            200,
            test_log
        )
        
        if post_success and isinstance(post_data, dict):
            if 'timestamp' in post_data and 'level' in post_data:
                print(f"   ✅ Log entry created successfully")
                return True
            else:
                print(f"   ❌ Invalid log entry response")
                return False
                
        return False

    def test_metrics_api(self):
        """Test metrics API endpoints"""
        print("\n📊 Testing Metrics API...")
        
        # Test GET current metrics
        current_success, metrics_data = self.run_test(
            "GET Current Metrics",
            "GET",
            "api/metrics",
            200
        )
        
        if not current_success:
            return False
            
        # Verify metrics structure
        required_fields = ['cpu_percent', 'memory_percent', 'ws_connections', 'job_count']
        if isinstance(metrics_data, dict):
            missing_fields = [field for field in required_fields if field not in metrics_data]
            if not missing_fields:
                print(f"   ✅ All required metrics fields present")
                print(f"   CPU: {metrics_data.get('cpu_percent', 'N/A')}%, Memory: {metrics_data.get('memory_percent', 'N/A')}%")
            else:
                print(f"   ❌ Missing fields: {missing_fields}")
                return False
        else:
            print(f"   ❌ Invalid metrics response format")
            return False
            
        # Test GET metrics history
        history_success, history_data = self.run_test(
            "GET Metrics History",
            "GET", 
            "api/metrics/history?limit=5",
            200
        )
        
        if history_success and isinstance(history_data, list):
            print(f"   ✅ Retrieved {len(history_data)} historical metrics")
            return True
        else:
            print(f"   ❌ Invalid metrics history response")
            return False

    def test_static_files(self):
        """Test static file accessibility including new frames"""
        print("\n📁 Testing Static Files...")
        static_files = [
            ("PWA Manifest", "manifest.json", 200),
            ("Service Worker", "sw.js", 200),
            ("Terminal Frame", "frames/terminal.html", 200),
            ("Agent Frame", "frames/agent.html", 200),
            ("Logs Frame", "frames/logs.html", 200),
            ("Metrics Frame", "frames/metrics.html", 200),
        ]
        
        results = []
        for name, path, expected_status in static_files:
            success, _ = self.run_test(name, "GET", path, expected_status)
            results.append(success)
        
        return all(results)

def main():
    print("🚀 Starting RSJ-V3 Backend Testing (Iteration 2)...")
    print("=" * 60)
    
    # Setup
    tester = RSJBackendTester()
    
    # Test backend API endpoints
    print("\n📡 Testing Core Backend API...")
    health_success, health_data = tester.test_health_endpoint()
    
    # Test jobs API
    jobs_success = tester.test_jobs_api()
    
    # Test terminal execution API
    terminal_success = tester.test_terminal_exec_api()
    
    # Test logs API
    logs_success = tester.test_logs_api()
    
    # Test metrics API
    metrics_success = tester.test_metrics_api()
    
    # Test static files
    print("\n📁 Testing Static Files...")
    static_success = tester.test_static_files()
    
    # Print results
    print("\n" + "=" * 60)
    print(f"📊 Tests passed: {tester.tests_passed}/{tester.tests_run}")
    
    if tester.failed_tests:
        print("\n❌ Failed Tests:")
        for failed in tester.failed_tests:
            print(f"  - {failed.get('test', 'Unknown')}: {failed}")
    
    success_rate = (tester.tests_passed / tester.tests_run * 100) if tester.tests_run > 0 else 0
    print(f"📈 Success Rate: {success_rate:.1f}%")
    
    # Summary by category
    categories = {
        "Health API": health_success,
        "Jobs API": jobs_success, 
        "Terminal API": terminal_success,
        "Logs API": logs_success,
        "Metrics API": metrics_success,
        "Static Files": static_success
    }
    
    print(f"\n📋 Category Results:")
    for category, success in categories.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {category}: {status}")
    
    return 0 if tester.tests_passed == tester.tests_run else 1

if __name__ == "__main__":
    sys.exit(main())