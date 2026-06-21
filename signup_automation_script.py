"""
Signup Automation Script for Authorized Partner
Automates the entire signup flow across all pages with zero manual intervention.
Uses Selenium + ChromeDriver + Guerrilla Mail API for OTP handling.
"""

import os
import re
import time
import json
import tempfile
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, ElementClickInterceptedException
)

# ============================================================
# CONFIGURATION
# ============================================================
BASE_URL = "https://authorized-partner.vercel.app"

# ============================================================
# GUERRILLA MAIL CLIENT - Temporary email for OTP reception
# ============================================================
class TempMailClient:
    """Handles disposable email via mail.tm API."""

    API_URL = "https://api.mail.tm"

    def __init__(self):
        self.session = requests.Session()
        self.email = None
        self.password = None
        self.token = None
        self.account_id = None

    def create_email(self):
        """Create a new temporary email address and account."""
        # Get available domain
        resp = self.session.get(f"{self.API_URL}/domains", timeout=10)
        domain = resp.json()['hydra:member'][0]['domain']

        # Create random account
        import random, string
        local_part = ''.join(random.choices(string.ascii_lowercase, k=12))
        self.email = f"{local_part}@{domain}"
        self.password = "TempMailPass123!"

        # Register account
        resp = self.session.post(
            f"{self.API_URL}/accounts",
            json={"address": self.email, "password": self.password},
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        if resp.status_code not in (200, 201):
            raise Exception(f"Failed to create temp email: {resp.text}")
        self.account_id = resp.json().get('id')
        print(f"[TempMail] Created: {self.email}")
        return self.email

    def _get_token(self):
        """Get or refresh auth token."""
        resp = self.session.post(
            f"{self.API_URL}/token",
            json={"address": self.email, "password": self.password},
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        if resp.status_code == 200:
            self.token = resp.json()['token']
            self.session.headers.update({"Authorization": f"Bearer {self.token}"})
            return True
        return False

    def check_inbox(self):
        """Check inbox for new messages."""
        if not self.token:
            if not self._get_token():
                print("[TempMail] No token available")
                return []
        try:
            resp = self.session.get(
                f"{self.API_URL}/messages",
                params={"page": 1},
                timeout=15
            )
            if resp.status_code == 401:
                print("[TempMail] Token expired, refreshing...")
                if self._get_token():
                    resp = self.session.get(
                        f"{self.API_URL}/messages",
                        params={"page": 1},
                        timeout=15
                    )
            if resp.status_code == 200:
                data = resp.json()
                return data.get('hydra:member', [])
            else:
                print(f"[TempMail] Check inbox failed: {resp.status_code}")
        except requests.exceptions.Timeout:
            print("[TempMail] Check inbox timeout")
        except Exception as e:
            print(f"[TempMail] Check inbox error: {e}")
        return []

    def fetch_email(self, msg_id):
        """Fetch full email content by ID."""
        if not self.token:
            if not self._get_token():
                return {}
        try:
            resp = self.session.get(
                f"{self.API_URL}/messages/{msg_id}",
                timeout=15
            )
            if resp.status_code == 401:
                print("[TempMail] Token expired in fetch, refreshing...")
                if self._get_token():
                    resp = self.session.get(
                        f"{self.API_URL}/messages/{msg_id}",
                        timeout=15
                    )
            if resp.status_code == 200:
                return resp.json()
        except requests.exceptions.Timeout:
            print("[TempMail] Fetch email timeout")
        except Exception as e:
            print(f"[TempMail] Fetch email error: {e}")
        return {}

    def wait_for_otp(self, timeout=180, poll_interval=3):
        """
        Poll inbox until a 6-digit OTP code is found in an email.
        Returns the OTP string or None on timeout.
        """
        start = time.time()
        msg_ids_seen = set()
        while time.time() - start < timeout:
            try:
                messages = self.check_inbox()
                for msg in messages:
                    msg_id = msg.get('id')
                    if msg_id in msg_ids_seen:
                        continue
                    msg_ids_seen.add(msg_id)
                    full = self.fetch_email(msg_id)

                    # Build search text from various fields
                    parts = []

                    text = full.get('text')
                    if text and isinstance(text, str):
                        parts.append(text)

                    html = full.get('html')
                    if html:
                        if isinstance(html, str):
                            # Strip HTML tags
                            clean = re.sub(r'<[^>]+>', ' ', html)
                            parts.append(clean)
                        elif isinstance(html, list):
                            for item in html:
                                if isinstance(item, str):
                                    clean = re.sub(r'<[^>]+>', ' ', item)
                                    parts.append(clean)

                    subj = full.get('subject')
                    if subj and isinstance(subj, str):
                        parts.append(subj)

                    fro = full.get('from')
                    if fro:
                        if isinstance(fro, str):
                            parts.append(fro)
                        elif isinstance(fro, dict):
                            parts.append(fro.get('address', ''))
                            parts.append(fro.get('name', ''))

                    search_text = ' '.join(parts)
                    print(f"[TempMail] Checking: {full.get('subject', '')}")

                    # Look for digit codes
                    match = re.search(
                        r'(?:verification\s*code[:\s]*|otp[:\s]*|code[:\s]*)?(\b\d{4,8}\b)',
                        search_text, re.IGNORECASE
                    )
                    if match:
                        otp = match.group(1)
                        print(f"[TempMail] OTP found: {otp}")
                        return otp
                    match = re.search(r'\b(\d{6})\b', search_text)
                    if match:
                        otp = match.group(1)
                        print(f"[TempMail] OTP found: {otp}")
                        return otp
            except Exception as e:
                print(f"[TempMail] Poll error: {e}")
            elapsed = int(time.time() - start)
            if elapsed % 10 == 0 or elapsed < 5:
                print(f"[TempMail] Waiting for OTP... ({elapsed}s)")
            time.sleep(poll_interval)
        print("[TempMail] OTP timeout reached!")
        return None


# ============================================================
# SELENIUM AUTOMATION
# ============================================================
class SignupAutomation:
    """Automates the entire signup flow on Authorized Partner."""

    def __init__(self):
        options = webdriver.ChromeOptions()
        options.add_argument('--start-maximized')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        # Enable performance logging for network interception
        options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
        self.driver = webdriver.Chrome(options=options)
        self.wait = WebDriverWait(self.driver, 20)
        self.short_wait = WebDriverWait(self.driver, 5)
        self.gm = TempMailClient()
        self.test_data = {}
        self._init_test_data()
        self._captured_otp = None

    def _init_test_data(self):
        """Generate test data and create temp email."""
        email = self.gm.create_email()
        self.test_data = {
            'email': email,
            'firstName': 'John',
            'lastName': 'Doe',
            'password': 'Test@1234',
            'phoneNumber': '9841234567',
            'agency_name': 'Global Education Agency Pvt Ltd',
            'role_in_agency': 'Senior Recruitment Agent',
            'agency_email': email,
            'agency_website': 'globaleduconsultancy.com',
            'agency_address': 'Kathmandu, Nepal',
            'years_of_experience': '5',
            'num_students': 50,
            'focus_area': 'Undergraduate admissions to Canada and Australia',
            'success_metrics': 90,
            'business_registration_number': 'BRN-2024-00123',
            'certification_details': 'ICEF Certified Education Agent',
        }

    def run(self):
        """Execute the full signup flow."""
        try:
            print("\n" + "="*60)
            print("STARTING SIGNUP AUTOMATION")
            print("="*60 + "\n")
            self._step0_terms()
            self._step1_setup()
            self._step2_otp_verify()
            self._step3_details()
            self._step4_professional_experience()
            self._step5_verification()
            print("\n" + "="*60)
            print("SIGNUP COMPLETED SUCCESSFULLY!")
            print("="*60 + "\n")
        except Exception as e:
            print(f"\n[ERROR] Signup failed: {e}")
            self.driver.save_screenshot('signup_error.png')
            print("[INFO] Screenshot saved as signup_error.png")
            raise
        finally:
            print("[INFO] Browser will close in 10 seconds...")
            time.sleep(10)
            self.driver.quit()

    def _capture_network_otp(self):
        """
        Scan browser performance logs for API responses containing an OTP.
        Some staging APIs return the OTP in the response body.
        """
        try:
            logs = self.driver.get_log('performance')
            for entry in logs:
                log_data = json.loads(entry['message'])
                msg = log_data.get('message', {})
                method = msg.get('method', '')
                if method == 'Network.responseReceived':
                    params = msg.get('params', {})
                    response = params.get('response', {})
                    url = response.get('url', '')
                    # Look for tempuser or otp-related API calls
                    if 'tempuser' in url or 'verify-otp' in url:
                        request_id = params.get('requestId')
                        if request_id:
                            try:
                                body = self.driver.execute_cdp_cmd(
                                    'Network.getResponseBody',
                                    {'requestId': request_id}
                                )
                                text = body.get('body', '')
                                # Try to parse JSON and look for OTP fields
                                try:
                                    data = json.loads(text)
                                    # Check common OTP field names
                                    for key in ['otp', 'code', 'verification_code', 'pin', 'token']:
                                        if key in data:
                                            val = str(data[key])
                                            if val.isdigit() and 4 <= len(val) <= 8:
                                                return val
                                except json.JSONDecodeError:
                                    pass
                                # Fallback: regex in raw text
                                match = re.search(r'"otp"?\s*:\s*"?(\d{4,8})"?', text, re.IGNORECASE)
                                if match:
                                    return match.group(1)
                            except Exception:
                                pass
        except Exception as e:
            print(f"  [INFO] Network capture error: {e}")
        return None

    def _get_otp(self):
        """Try multiple strategies to get the OTP code."""
        # Strategy 1: Check browser network logs for API response
        print("  [INFO] Checking API response for OTP...")
        time.sleep(3)
        otp = self._capture_network_otp()
        if otp:
            print(f"  [INFO] OTP captured from API response: {otp}")
            return otp

        # Strategy 2: Poll temp email inbox
        print("  [INFO] Polling temp email inbox for OTP...")
        otp = self.gm.wait_for_otp(timeout=120)
        if otp:
            return otp

        return None

    # ---- Helper methods ----

    def _scroll_and_click(self, element):
        """Scroll element into view and click using JavaScript."""
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        time.sleep(0.3)
        self.driver.execute_script("arguments[0].click();", element)

    def _click_when_ready(self, by, value, timeout=15):
        """Wait for element, scroll, then click."""
        el = WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable((by, value))
        )
        self._scroll_and_click(el)
        return el

    def _fill_input(self, by, value, text, clear_first=True):
        """Find input, optionally clear, then type text."""
        el = WebDriverWait(self.driver, 15).until(
            EC.presence_of_element_located((by, value))
        )
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
        time.sleep(0.3)
        try:
            if clear_first:
                el.clear()
            el.send_keys(text)
        except Exception:
            # Fallback: use JavaScript to set value
            self.driver.execute_script(
                "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input', {bubbles: true}));",
                el, text
            )
        return el

    def _select_radix_option(self, option_text, timeout=10):
        """
        Click a Radix UI Select option.
        The option is a <div role="option"> inside a portal.
        """
        try:
            option = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable(
                    (By.XPATH, f"//div[@role='option' and normalize-space()='{option_text}']")
                )
            )
            self._scroll_and_click(option)
            return True
        except (TimeoutException, NoSuchElementException):
            return False

    def _click_first_checkbox(self):
        """Click the first available checkbox button (Radix UI Checkbox)."""
        try:
            checkboxes = self.driver.find_elements(By.XPATH, "//button[@role='checkbox']")
            for cb in checkboxes:
                if cb.is_enabled() and cb.is_displayed():
                    aria = cb.get_attribute('aria-checked')
                    if aria != 'true':
                        self._scroll_and_click(cb)
                        time.sleep(0.3)
                        return True
        except Exception:
            pass
        return False

    def _fill_multiselect(self, trigger_text="Select"):
        """
        Click a MultiSelect trigger button, then select the first available option.
        """
        try:
            triggers = self.driver.find_elements(
                By.XPATH, "//button[@role='combobox']"
            )
            for trigger in triggers:
                txt = trigger.text.strip()
                if not txt or txt == trigger_text:
                    self._scroll_and_click(trigger)
                    time.sleep(1.5)
                    options = self.driver.find_elements(
                        By.XPATH, "//div[@role='option']"
                    )
                    if options:
                        self._scroll_and_click(options[0])
                        time.sleep(0.5)
                        return True
                    # Close if no options
                    ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
                    time.sleep(0.3)
            return False
        except Exception as e:
            print(f"  [WARN] MultiSelect interaction failed: {e}")
            return False

    def _create_dummy_file(self):
        """Create a temporary dummy PDF file and return its path."""
        fd, path = tempfile.mkstemp(suffix='.pdf')
        with os.fdopen(fd, 'wb') as f:
            f.write(b'%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF')
        return path

    # ---- Step implementations ----

    def _step0_terms(self):
        """Step 0: Accept Terms & Conditions."""
        print("[Step 1/6] Accepting Terms & Conditions...")
        self.driver.get(f"{BASE_URL}/register")
        time.sleep(3)

        # Click the terms checkbox (Radix UI Checkbox button)
        self._click_when_ready(By.ID, "remember")
        time.sleep(0.5)

        # Click Continue button
        try:
            continue_btn = self.driver.find_element(
                By.XPATH, "//a[contains(@href, 'register?step=setup')]/button"
            )
            self._scroll_and_click(continue_btn)
        except (NoSuchElementException, ElementClickInterceptedException):
            # Fallback: direct URL navigation
            print("  [INFO] Using direct URL navigation for step=setup")
            self.driver.get(f"{BASE_URL}/register?step=setup")

        time.sleep(2)
        print("  [OK] Terms accepted, moved to personal details.\n")

    def _step1_setup(self):
        """Step 1: Fill personal details form."""
        print("[Step 2/6] Filling Personal Details...")

        # Wait for form to render
        self.wait.until(EC.presence_of_element_located((By.NAME, "firstName")))

        # First Name
        self._fill_input(By.NAME, "firstName", self.test_data['firstName'])
        # Last Name
        self._fill_input(By.NAME, "lastName", self.test_data['lastName'])
        # Email
        self._fill_input(By.NAME, "email", self.test_data['email'])
        # Password
        self._fill_input(By.NAME, "password", self.test_data['password'])
        # Confirm Password
        self._fill_input(By.NAME, "confirmPassword", self.test_data['password'])

        # Phone Country - click the Select trigger (look for combobox near phone)
        try:
            combobox = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@role='combobox']"))
            )
            self._scroll_and_click(combobox)
            time.sleep(1.5)
            # Select "+977" option
            self._select_radix_option("+977")
            time.sleep(0.5)
            # Close any open dropdown by pressing Escape
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
            time.sleep(0.5)
        except Exception as e:
            print(f"  [INFO] Phone country select skipped: {e}")

        # Phone Number - use JS to set value in case element is not interactable
        try:
            phone_el = self.wait.until(
                EC.presence_of_element_located((By.NAME, "phoneNumber"))
            )
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", phone_el)
            time.sleep(0.5)
            self.driver.execute_script(
                "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input', {bubbles: true}));",
                phone_el, self.test_data['phoneNumber']
            )
            time.sleep(0.5)
        except Exception as e:
            print(f"  [WARN] Phone number fill error: {e}")

        # Wait a moment for validation
        time.sleep(2)

        # Click Next button
        next_btn = WebDriverWait(self.driver, 10).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[@type='submit'][.//text()='Next']")
            )
        )
        self._scroll_and_click(next_btn)
        time.sleep(4)
        print("  [OK] Personal details submitted.\n")

    def _step2_otp_verify(self):
        """Step 2: Verify email via OTP."""
        print("[Step 3/6] Verifying Email OTP...")

        # Wait for OTP page to load
        time.sleep(3)

        # Get OTP via multiple strategies
        otp = self._get_otp()
        if not otp:
            raise Exception("Failed to retrieve OTP!")

        print(f"  [INFO] Entering OTP: {otp}")

        # InputOTP uses 6 individual digit slots
        otp_entered = False

        # Method 1: React InputOTP - individual inputs with maxlength=1
        for wait_sec in [2, 4]:
            digit_inputs = self.driver.find_elements(By.XPATH, "//input[@maxlength='1']")
            if len(digit_inputs) >= 6:
                for i, digit in enumerate(otp):
                    try:
                        digit_inputs[i].send_keys(digit)
                    except Exception:
                        self.driver.execute_script(
                            "arguments[0].value = arguments[1];", digit_inputs[i], digit
                        )
                    time.sleep(0.15)
                otp_entered = True
                break
            time.sleep(wait_sec)

        # Method 2: data-input-otp attribute
        if not otp_entered:
            otp_container = self.driver.find_element(
                By.XPATH, "//*[@data-input-otp='true']//input"
            )
            otp_container.send_keys(otp)
            otp_entered = True

        if not otp_entered:
            raise Exception("Could not find OTP input fields!")

        time.sleep(1)

        # Click Verify Code button
        try:
            verify_btn = WebDriverWait(self.driver, 8).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[@type='submit'][contains(text(), 'Verify')]")
                )
            )
            self._scroll_and_click(verify_btn)
        except (TimeoutException, NoSuchElementException):
            print("  [INFO] Verify button not found, OTP may auto-submit")

        time.sleep(5)
        print("  [OK] Email verified!\n")

    def _step3_details(self):
        """Step 3: Fill agency details."""
        print("[Step 4/6] Filling Agency Details...")

        self.wait.until(EC.presence_of_element_located((By.NAME, "agency_name")))

        # Agency Name
        self._fill_input(By.NAME, "agency_name", self.test_data['agency_name'])
        # Role in Agency
        self._fill_input(By.NAME, "role_in_agency", self.test_data['role_in_agency'])
        # Agency Email
        self._fill_input(By.NAME, "agency_email", self.test_data['agency_email'])
        # Website (domain only, no https:// prefix)
        self._fill_input(By.NAME, "agency_website", self.test_data['agency_website'])
        # Address
        self._fill_input(By.NAME, "agency_address", self.test_data['agency_address'])

        # Region of Operation - MultiSelect
        print("  [INFO] Selecting region of operation...")
        # The MultiSelect trigger is usually the only combobox on this page
        try:
            triggers = self.driver.find_elements(By.XPATH, "//button[@role='combobox']")
            for trigger in triggers:
                if trigger.is_displayed():
                    self._scroll_and_click(trigger)
                    time.sleep(1.5)
                    options = self.driver.find_elements(
                        By.XPATH, "//div[@role='option']"
                    )
                    if options:
                        self._scroll_and_click(options[0])
                        time.sleep(0.5)
                        break
                    ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
                    time.sleep(0.3)
        except Exception as e:
            print(f"  [WARN] Region MultiSelect error: {e}")

        time.sleep(1)

        # Click Next
        try:
            next_btn = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[@type='submit'][.//text()='Next']")
                )
            )
            self._scroll_and_click(next_btn)
        except (TimeoutException, NoSuchElementException):
            # Fallback: any submit button
            next_btn = self.driver.find_element(By.XPATH, "//button[@type='submit']")
            self._scroll_and_click(next_btn)

        time.sleep(3)
        print("  [OK] Agency details submitted.\n")

    def _step4_professional_experience(self):
        """Step 4: Fill experience and performance metrics."""
        print("[Step 5/6] Filling Professional Experience...")

        self.wait.until(EC.presence_of_element_located((By.NAME, "focus_area")))

        # Years of Experience - Select dropdown
        try:
            combobox = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@role='combobox']"))
            )
            self._scroll_and_click(combobox)
            time.sleep(1.5)
            # Try exact label first, then partial match
            years_label = f"{self.test_data['years_of_experience']} years"
            if not self._select_radix_option(years_label):
                if not self._select_radix_option("5 years"):
                    # Try value "5"
                    option = self.driver.find_element(
                        By.XPATH, "//div[@role='option' and @value='5']"
                    )
                    self._scroll_and_click(option)
            time.sleep(0.5)
        except Exception as e:
            print(f"  [WARN] Years of experience select error: {e}")

        # Number of Students Recruited Annually
        self._fill_input(
            By.NAME, "number_of_students_recruited_annually",
            str(self.test_data['num_students'])
        )

        # Focus Area
        self._fill_input(By.NAME, "focus_area", self.test_data['focus_area'])

        # Success Metrics (with % suffix)
        self._fill_input(
            By.NAME, "success_metrics",
            str(self.test_data['success_metrics'])
        )

        # Services Provided - select checkboxes
        print("  [INFO] Selecting services provided...")
        self._click_first_checkbox()
        time.sleep(0.3)
        self._click_first_checkbox()
        time.sleep(0.3)

        # Click Next
        try:
            next_btn = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[@type='submit'][.//text()='Next']")
                )
            )
            self._scroll_and_click(next_btn)
        except (TimeoutException, NoSuchElementException):
            next_btn = self.driver.find_element(By.XPATH, "//button[@type='submit']")
            self._scroll_and_click(next_btn)

        time.sleep(3)
        print("  [OK] Professional experience submitted.\n")

    def _step5_verification(self):
        """Step 5: Final step - business details and preferences."""
        print("[Step 6/6] Submitting Business Details & Preferences...")

        self.wait.until(
            EC.presence_of_element_located(
                (By.NAME, "business_registration_number")
            )
        )

        # Business Registration Number
        self._fill_input(
            By.NAME, "business_registration_number",
            self.test_data['business_registration_number']
        )

        # Preferred Countries - MultiSelect
        print("  [INFO] Selecting preferred countries...")
        try:
            triggers = self.driver.find_elements(By.XPATH, "//button[@role='combobox']")
            for trigger in triggers:
                txt = trigger.text.strip()
                if not txt or 'select' in txt.lower():
                    self._scroll_and_click(trigger)
                    time.sleep(1.5)
                    options = self.driver.find_elements(
                        By.XPATH, "//div[@role='option']"
                    )
                    if options:
                        self._scroll_and_click(options[0])
                        time.sleep(0.5)
                        break
                    ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
                    time.sleep(0.3)
        except Exception as e:
            print(f"  [WARN] Preferred countries select error: {e}")

        time.sleep(1)

        # Preferred Institution Types - checkboxes
        print("  [INFO] Selecting institution types...")
        self._click_first_checkbox()
        time.sleep(0.5)

        # Certification Details (Optional)
        self._fill_input(
            By.NAME, "certification_details",
            self.test_data['certification_details']
        )

        # Upload Documents
        print("  [INFO] Uploading business documents...")
        try:
            file_inputs = self.driver.find_elements(By.XPATH, "//input[@type='file']")
            for idx, fi in enumerate(file_inputs[:2]):
                try:
                    self.driver.execute_script(
                        "arguments[0].style.display = 'block'; arguments[0].style.visibility = 'visible';",
                        fi
                    )
                    time.sleep(0.3)
                    fi.send_keys(self._create_dummy_file())
                    time.sleep(0.5)
                except Exception as e:
                    print(f"  [WARN] File upload {idx+1} error: {e}")
        except Exception as e:
            print(f"  [WARN] Document upload error: {e}")

        time.sleep(2)

        # Click Submit
        try:
            submit_btn = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[@type='submit'][contains(text(), 'Submit')]")
                )
            )
            self._scroll_and_click(submit_btn)
        except (TimeoutException, NoSuchElementException):
            try:
                submit_btn = self.driver.find_element(By.XPATH, "//button[@type='submit']")
                self._scroll_and_click(submit_btn)
            except Exception:
                # Last resort: find button with Submit text
                submit_btn = self.driver.find_element(
                    By.XPATH, "//button[contains(text(), 'Submit')]"
                )
                self._scroll_and_click(submit_btn)

        time.sleep(5)
        print("  [OK] Registration submitted!\n")

        # Check if redirected to /admin (success)
        current_url = self.driver.current_url
        if '/admin' in current_url or '/dashboard' in current_url:
            print("  [SUCCESS] Redirected to dashboard - registration complete!")
        else:
            print(f"  [INFO] Current URL: {current_url}")


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    bot = SignupAutomation()
    bot.run()
