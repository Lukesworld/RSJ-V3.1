import requests
import sys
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
        """Test the health endpoint"""
        return self.run_test(
            "Health Endpoint",
            "GET",
            "api/health",
            200
        )

    def test_static_files(self):
        """Test static file accessibility"""
        static_files = [
            ("PWA Manifest", "manifest.json", 200),
            ("Service Worker", "sw.js", 200),
            ("Terminal Frame", "frames/terminal.html", 200),
            ("Agent Frame", "frames/agent.html", 200),
            ("Icon 192", "icons/icon-192.png", 200),
            ("Icon 512", "icons/icon-512.png", 200),
        ]
        
        results = []
        for name, path, expected_status in static_files:
            success, _ = self.run_test(name, "GET", path, expected_status)
            results.append(success)
        
        return all(results)

def main():
    print("🚀 Starting RSJ-V3 Backend Testing...")
    print("=" * 50)
    
    # Setup
    tester = RSJBackendTester()
    
    # Test backend API
    print("\n📡 Testing Backend API...")
    health_success, health_data = tester.test_health_endpoint()
    
    # Test static files
    print("\n📁 Testing Static Files...")
    static_success = tester.test_static_files()
    
    # Print results
    print("\n" + "=" * 50)
    print(f"📊 Tests passed: {tester.tests_passed}/{tester.tests_run}")
    
    if tester.failed_tests:
        print("\n❌ Failed Tests:")
        for failed in tester.failed_tests:
            print(f"  - {failed.get('test', 'Unknown')}: {failed}")
    
    success_rate = (tester.tests_passed / tester.tests_run * 100) if tester.tests_run > 0 else 0
    print(f"📈 Success Rate: {success_rate:.1f}%")
    
    return 0 if tester.tests_passed == tester.tests_run else 1

if __name__ == "__main__":
    sys.exit(main())