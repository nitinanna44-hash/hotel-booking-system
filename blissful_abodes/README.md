# BLISSFUL ABODES — Cloud-Based 5-Star Hotel Booking System

> **"Experience Luxury. Discover Comfort."**

Blissful Abodes is a full-stack, cloud-ready hotel reservation and operations platform built with **Python Flask**, **Bootstrap 5**, **Chart.js**, **ReportLab PDF generation**, **AWS DynamoDB**, **AWS SNS**, and **AWS EC2/IAM**.

---

## Key Features

- **Luxury 5-Star Storefront**: Deep navy, brushed gold, warm beige, and white editorial hospitality design across 13 dedicated pages (`index`, `rooms`, `room_details`, `login`, `register`, `booking`, `confirmation`, `receipt`, `guest_dashboard`, `staff_dashboard`, `admin_dashboard`, `about`, `contact`).
- **105 Curated Hotel Rooms Across 7 Categories**:
  - Standard Room (`BA-101` – `BA-115`)
  - Deluxe Room (`BA-201` – `BA-215`)
  - Premium Room (`BA-301` – `BA-315`)
  - Executive Suite (`BA-401` – `BA-415`)
  - Luxury Suite (`BA-501` – `BA-515`)
  - Family Room (`BA-601` – `BA-615`)
  - Presidential Suite (`BA-701` – `BA-715`)
  - Each room includes unique ID, name, wing, floor, view, price, capacity, bed type, facilities, interior image, and generated architectural floorplan SVG.
- **Real-Time Booking & Overlap Prevention**:
  - Live AJAX availability & pricing calculation (`/api/rooms/<room_id>/availability`) plus strict server-side date-overlap validation (`check_in < existing_out and check_out > existing_in`).
  - Automatic calculation of nights, room subtotal, promo codes (`BLISS15` for 15% off 3+ nights, `VIP10` for 10% off), 12% taxes, 5% service charge, and $25/night resort fee.
- **Official PDF Receipts**: Branded ReportLab PDF download (`/booking/receipt/<booking_id>/pdf`) and printable HTML receipt.
- **Role-Based Dashboards (RBAC)**:
  - **Guest Dashboard**: Upcoming/past stays, cancellation, PDF receipt download, profile & password updates, SNS alert history.
  - **Staff Dashboard**: Search by Booking ID or guest, Check-In / Check-Out / Cancel workflows, live occupancy %, room status management across all 105 rooms.
  - **Admin Dashboard**: Executive KPIs, Chart.js revenue & category analytics, Rooms CRUD + image uploads, Reservations, Users & RBAC, Staff directory, Room Categories, Website CMS, and AWS SNS logs.

---

## Project Structure

```text
blissful_abodes/
├── app.py                        # Flask app factory, CSRF protection, error handlers, startup seeding
├── config.py                     # Environment-driven configuration
├── requirements.txt              # Python dependencies
├── .env.example                  # Sample environment variables (never commit .env)
├── aws/
│   ├── iam_ec2_policy.json       # Least-privilege IAM policy for EC2 instance profile
│   ├── setup_dynamodb.py         # Provisions all DynamoDB tables & GSIs
│   ├── blissful-abodes.service   # systemd unit file for Gunicorn
│   └── nginx_blissful_abodes.conf# Nginx reverse-proxy config
├── routes/
│   ├── __init__.py               # RBAC decorators & server-side pricing engine
│   ├── auth.py                   # Login, registration, logout
│   ├── rooms.py                  # Storefront, 105-room catalog, filters, availability API, about, contact
│   ├── bookings.py               # Booking creation, confirmation, HTML/PDF receipt, cancellation
│   ├── guest.py                  # Guest dashboard & profile management
│   ├── staff.py                  # Staff check-in/out & room status dashboard
│   └── admin.py                  # Admin analytics, CRUD, image uploads, CMS
├── services/
│   ├── dynamodb_service.py       # Boto3 DynamoDB service + local JSON dev store
│   ├── sns_service.py            # AWS SNS notifications + DynamoDB notification audit log
│   ├── receipt_service.py        # ReportLab luxury PDF receipt generator
│   └── seed_service.py           # Seeds 105 unique rooms, demo accounts, staff, bookings, content
├── templates/                    # 13+ Jinja2 Bootstrap 5 HTML templates
└── static/
    ├── css/style.css
    ├── js/main.js
    └── images/                   # Hotel artwork, room photos, uploads/, floorplans/
```

---

## Running Locally (Before AWS Deployment)

1. **Navigate to the project directory**:
   ```bash
   cd blissful_abodes
   ```

2. **Create and activate a Python 3.11+ virtual environment**:
   ```bash
   # Windows PowerShell
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # macOS / Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**:
   ```bash
   cp .env.example .env
   ```
   By default, `.env.example` sets `USE_LOCAL_DB=True` and `SNS_ENABLED=False` so you can test the entire platform locally immediately without AWS credentials.

5. **Run the Flask application**:
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser. On first boot, `seed_all_if_empty()` populates all **105 rooms**, **floorplan SVGs**, **sample bookings**, **staff**, and **demo accounts**.

### Demo Accounts (Seeded Automatically)

| Role | Email | Password |
| --- | --- | --- |
| **Guest** | `guest@blissfulabodes.com` | `Guest@2026` |
| **Staff** | `staff@blissfulabodes.com` | `Staff@2026` |
| **Administrator** | `admin@blissfulabodes.com` | `Admin@2026` |

> **Security Note**: Rotate or delete demo accounts before going live in production.

---

## AWS Cloud Architecture & Deployment Guide

### 1. AWS IAM Role (Least Privilege — Zero Hardcoded Keys)
1. Open the **AWS IAM Console** &rarr; **Policies** &rarr; **Create policy** (JSON).
2. Paste the contents of [`aws/iam_ec2_policy.json`](aws/iam_ec2_policy.json), scoping `dynamodb:*` to `BlissfulAbodes_*` tables/indexes and `sns:Publish` to `blissful-abodes-*` topics.
3. Create an **IAM Role** for **AWS Service &rarr; EC2** and attach this policy (`BlissfulAbodesEC2Role`).
4. Attach `BlissfulAbodesEC2Role` to your EC2 instance. Boto3 will automatically obtain temporary STS credentials from the EC2 Instance Metadata Service (IMDSv2) without storing `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY`.

### 2. AWS DynamoDB Tables
Tables created by [`aws/setup_dynamodb.py`](aws/setup_dynamodb.py):
- `BlissfulAbodes_Users` — PK: `user_id` (S), GSI: `EmailIndex` (`email`)
- `BlissfulAbodes_Rooms` — PK: `room_id` (S), GSI: `CategoryPriceIndex` (`category`, `price_per_night`)
- `BlissfulAbodes_Bookings` — PK: `booking_id` (S), GSIs: `UserBookingsIndex` (`user_id`, `created_at`) & `RoomBookingsIndex` (`room_id`, `check_in`)
- `BlissfulAbodes_Staff` — PK: `staff_id` (S), GSI: `DepartmentIndex` (`department`, `staff_id`)
- `BlissfulAbodes_Notifications` — PK: `recipient_scope` (S), SK: `notification_id` (S)
- `BlissfulAbodes_SiteContent` — PK: `content_key` (S)

Run once from EC2 (or a machine with IAM permissions):
```bash
python aws/setup_dynamodb.py
```

### 3. AWS SNS Email Notifications
1. In the **AWS SNS Console**, create three Standard topics:
   - `blissful-abodes-guest-alerts`
   - `blissful-abodes-staff-alerts`
   - `blissful-abodes-admin-alerts`
2. Create **Email** subscriptions for your staff/admin recipients and **confirm** each verification email sent by AWS SNS.
3. Copy the three Topic ARNs into `.env`:
   ```ini
   SNS_ENABLED=True
   SNS_GUEST_TOPIC_ARN=arn:aws:sns:us-east-1:<ACCOUNT_ID>:blissful-abodes-guest-alerts
   SNS_STAFF_TOPIC_ARN=arn:aws:sns:us-east-1:<ACCOUNT_ID>:blissful-abodes-staff-alerts
   SNS_ADMIN_TOPIC_ARN=arn:aws:sns:us-east-1:<ACCOUNT_ID>:blissful-abodes-admin-alerts
   ```

### 4. AWS EC2 Production Deployment (Ubuntu 22.04/24.04 + Gunicorn + Nginx)
1. Launch an **Ubuntu EC2 instance** (e.g., `t3.small`) with the `BlissfulAbodesEC2Role` IAM role attached.
2. Security Group inbound rules: allow **SSH (22)** from your IP, **HTTP (80)**, and **HTTPS (443)** from `0.0.0.0/0`.
3. Install system packages & deploy code:
   ```bash
   sudo apt update && sudo apt install -y python3-pip python3-venv nginx git
   sudo mkdir -p /opt/blissful_abodes
   sudo chown ubuntu:ubuntu /opt/blissful_abodes
   # Copy or clone blissful_abodes into /opt/blissful_abodes
   cd /opt/blissful_abodes
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
4. Configure `/opt/blissful_abodes/.env`:
   ```ini
   FLASK_ENV=production
   SECRET_KEY=<generate-via-python-secrets-token_hex-32>
   SESSION_COOKIE_SECURE=True
   USE_LOCAL_DB=False
   AWS_REGION=us-east-1
   SNS_ENABLED=True
   ```
5. Provision DynamoDB tables and verify seeding:
   ```bash
   python aws/setup_dynamodb.py
   python -c "from app import app; print('Seeded DynamoDB successfully')"
   ```
6. Enable Gunicorn systemd service & Nginx:
   ```bash
   sudo cp aws/blissful-abodes.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now blissful-abodes

   sudo cp aws/nginx_blissful_abodes.conf /etc/nginx/sites-available/blissful_abodes
   sudo ln -s /etc/nginx/sites-available/blissful_abodes /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl restart nginx
   ```
7. Enable HTTPS with Let's Encrypt Certbot:
   ```bash
   sudo apt install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d yourdomain.com
   ```
