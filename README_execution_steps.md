# Signup Automation Script - Execution Guide

## Overview

This script automates the entire signup flow on **Authorized Partner** (`https://authorized-partner.vercel.app/`). It handles all 6 pages of the registration process with **zero manual intervention**, including email OTP verification via a disposable email service.

## Prerequisites

| Requirement | Version |
|---|---|
| **Python** | 3.9+ (tested on 3.12) |
| **Google Chrome** | Latest (tested on v149) |
| **pip** | Latest |

No manual ChromeDriver setup needed — `webdriver-manager` handles it automatically.

## Installation

```bash
# Install required packages
pip install selenium webdriver-manager requests
```

## Files

| File | Description |
|---|---|
| `signup_automation_script.py` | The automation script |
| `README_execution_steps.md` | This file |

## How to Run

```bash
python signup_automation_script.py
```

The script will:
1. Launch Chrome browser
2. Navigate to the registration page
3. Create a temporary email via **Guerrilla Mail API**
4. Fill all 6 form steps automatically
5. Fetch the OTP code from the temp inbox
6. Submit the complete registration

## What It Automates (6 Steps)

| Step | Page | Action |
|---|---|---|
| 1 | Terms & Conditions | Accepts T&C, clicks Continue |
| 2 | Personal Details | Fills name, email (temp), password, phone |
| 3 | Email OTP Verification | Reads OTP from inbox, enters code |
| 4 | Agency Details | Fills agency name, role, email, website, address, region |
| 5 | Professional Experience | Selects years, enters metrics, selects services |
| 6 | Business Verification | Reg number, preferences, documents, Submit |

## Test Data Used

| Field | Value |
|---|---|
| First Name | John |
| Last Name | Doe |
| Password | Test@1234 |
| Phone | +977-9841234567 |
| Agency Name | Global Education Agency Pvt Ltd |
| Role | Senior Recruitment Agent |
| Agency Website | globaleduconsultancy.com |
| Address | Kathmandu, Nepal |
| Experience | 5 years |
| Students/Year | 50 |
| Focus Area | Undergraduate admissions to Canada and Australia |
| Success Rate | 90% |
| Business Reg No | BRN-2024-00123 |
| Email | Auto-generated via Guerrilla Mail API |

## How OTP Handling Works

1. Script calls `https://api.guerrillamail.com/ajax.php?f=get_email_address` to get a temp email
2. Uses this email during registration
3. Polls the Guerrilla Mail inbox every 5 seconds for up to 2 minutes
4. Extracts the 6-digit OTP code from the email body
5. Enters the OTP into the verification form

## Troubleshooting

| Issue | Fix |
|---|---|
| ChromeDriver error | Run `webdriver-manager` or update Chrome |
| OTP not received | Increase `timeout` in `wait_for_otp()` (default: 120s) |
| Element not found | Check if website structure has changed |
| Signup fails mid-way | Screenshot saved as `signup_error.png` |

## Framework & Libraries

- **Selenium 4.33.0** - Browser automation
- **webdriver-manager 4.1.2** - Automatic ChromeDriver management
- **requests** - HTTP calls to Guerrilla Mail API
- **Python 3.12** - Runtime
