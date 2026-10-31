# ParkSmart User Manual
## Operational Guide for Administrators & Parking Attendants
**Application:** ParkSmart — Smart Parking Management System  
**Version:** 1.0.0 (Production Edition)

---

## 1. System Launch & Initial Setup

### 1.1 Starting the Application
Open a terminal in the application directory and run:

```bash
python main.py
```

### 1.2 First-Run Administrator Setup
When launched on a fresh installation, ParkSmart automatically detects that no administrator account exists and displays the **Initial System Setup** wizard:
1. Enter your **Full Name** (e.g. `Chief Administrator`).
2. Choose an **Administrator Username** (e.g. `admin`).
3. Set a strong password (minimum 6 characters, containing both letters and numbers).
4. Re-enter the password in the **Confirm Password** field.
5. Click **Create Administrator & Launch**.

The account is securely initialized with PBKDF2 encryption, and the system automatically logs you into the Executive Dashboard.

---

## 2. Authentication & Theme Management

### 2.1 Logging In
1. Enter your assigned **Username** and **Password**.
2. Press `Enter` or click **Sign In**.
3. If credentials are correct, you are directed to the main window.
4. If an account is deactivated or invalid credentials are provided, a clear error message is shown.

### 2.2 Dark & Light Mode
In the top right navigation bar, click the **Theme Toggle** button (`☀️ Light` or `🌙 Dark`).
- The entire interface instantly updates its colors and contrast.
- Your selected theme is permanently saved in the local database and persists across reboots.

---

## 3. Daily Attendant Operations

### 3.1 Registering Vehicle Entry
1. In the sidebar, click **🚗 Vehicle Entry**.
2. Enter the **Vehicle Registration Number** (e.g. `MH12AB1234`). Redundant spaces are automatically normalized to standard uppercase format.
3. Select the **Vehicle Type** (`Car`, `Bike`, `Scooter`, or `Other`).
4. Select an **Assigned Parking Slot** from the dropdown menu (only available and enabled slots are shown).
5. (Optional) Enter the customer's name and contact phone number.
6. Review the **Live Fee Calculation Preview** showing the base hourly rate and vehicle multiplier.
7. Click **Confirm & Register Vehicle Entry**.
8. A success notification confirms the entry, and the slot status updates to `Occupied` on the Dashboard.

### 3.2 Vehicle Exit & Checkout
1. In the sidebar, click **💳 Vehicle Exit & Bill**.
2. In the search box, enter either the **Vehicle Registration Number** or the **Slot ID** (e.g. `P005`).
3. Click **Search Vehicle** (or press `Enter`).
4. Review the checkout summary:
   - Vehicle information and entry timestamp.
   - Total parking duration.
   - Chargeable hours and applied rates.
   - Total amount due.
5. Click **Confirm Checkout & Print Receipt**.
6. A thermal receipt modal opens displaying the official parking receipt with receipt number (`REC-YYYYMMDD-XXXX`).
7. Close the receipt dialog. The slot is automatically released and marked `Available`.

---

## 4. Administrative Management (Admin Role)

### 4.1 Dynamic Capacity Adjustment
1. In the sidebar, click **🅿️ Slots & Pricing**.
2. Click **⚙ Adjust Capacity** in the top toolbar.
3. Review the safety rules and enter the new desired capacity (1 to 500).
4. Click **Apply Capacity Change**:
   - **Expansion**: Creates new sequential slots (`P021`, `P022`, ...) with standard rates.
   - **Contraction**: Safely removes slots from the highest number down. If any target slot is currently occupied, ParkSmart halts the operation and reports which slot is in use. Past transaction records are permanently preserved.

### 4.2 Individual Slot Pricing Configuration
1. In the sidebar, click **🅿️ Slots & Pricing**.
2. Locate the target slot card (e.g. `P001` or `P020`).
3. Click the slot status badge (marked with `✏️`).
4. In the pricing dialog:
   - Select the **Category** (`Standard`, `Premium`, `VIP`, `Disabled/EV`).
   - Enter the new **Hourly Rate** (e.g. `45.00`).
   - Enter the **Reason for Change** for audit tracking.
5. Click **Save Price Changes**. The rate updates immediately and is logged into the rate history table.

### 4.3 Employee Account Management
1. In the sidebar, click **👥 Employees**.
2. To create an account, click **➕ Add New Employee**:
   - Provide Full Name, Username, Role (`Attendant` or `Admin`), and Password.
   - Click **Create Account**.
3. To reset an employee's password, click **Reset Pwd** next to their name.
4. To deactivate a staff member, click **Deactivate**. (ParkSmart will block any attempt to deactivate the sole active Administrator account).

---

## 5. TQM Q09 Defect Tracking

1. In the sidebar, click **🐛 Bug Tracker (Q09)**.
2. Click **🐛 Log New Defect**.
3. Provide:
   - Defect Title and Severity (`Critical`, `High`, `Medium`, `Low`).
   - Priority (`Urgent`, `High`, `Medium`, `Low`).
   - Detailed Description, Steps to Reproduce, Expected Result, and Actual Result.
4. Click **Submit Defect to Tracker**.
5. To update status or record a resolution, click **Details →** on any bug card, select the new status (`In Progress`, `Resolved`, `Closed`), enter resolution notes, and click **Update**.
6. Click **📥 Export CSV** to download the complete defect register.

---

## 6. Financial Reports & Analytics

1. In the sidebar, click **📈 Reports & Analytics**.
2. Review real-time financial KPI cards (Today's, Weekly, Monthly, and All-Time revenue).
3. Inspect the **7-Day Daily Revenue Trend** bar chart and **Vehicle Type Distribution** donut chart.
4. Click **📥 Export Financial CSV** to save an executive financial summary file.

