# 📸 Instagram Comment-to-DM Automation Tool

> **ManyChat-style automation** — when someone comments a keyword on your Instagram post, the tool automatically replies to the comment AND sends them a private DM. Built on the **official Instagram Graph API** only.

---

## ✨ Features

| Feature | Details |
|---------|---------|
| 🔑 Keyword Triggers | Comma-separated, case-insensitive partial match |
| 💬 Auto Comment Reply | Public reply to the triggering comment |
| ✉️ Auto DM | Private DM to the commenter |
| 🔁 Deduplication | Each comment is processed exactly once |
| 🚀 Campaign Management | Multiple campaigns per account, per post |
| 📊 Dashboard | Dark-mode SPA — Settings + Campaigns tabs |
| 🔐 Secure Webhook | HMAC SHA-256 signature validation |
| 🐳 Cloud-Ready | Dockerfile + `railway.toml` + `render.yaml` |
| 💚 Health Check | `GET /health` → `{"status": "ok"}` |

---

## 🚀 Quick Start (Local)

### 1. Clone / download this project

```bash
git clone <your-repo>
cd instagram-dm-tool
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your values (see the [Instagram API Setup](#instagram-api-setup) section below).

### 5. Run the server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000/dashboard** in your browser.

---

## 📁 Project Structure

```
instagram-dm-tool/
├── main.py              # FastAPI app entry point
├── instagram.py         # Instagram Graph API client
├── models.py            # SQLAlchemy ORM models
├── database.py          # DB session setup
├── routes/
│   ├── webhook.py       # GET+POST /webhook/instagram
│   ├── dashboard.py     # GET /dashboard
│   └── api.py           # REST API (campaigns + config)
├── static/
│   ├── app.css          # Dark-mode design system
│   └── app.js           # Vanilla JS SPA logic
├── templates/
│   └── dashboard.html   # Jinja2 HTML template
├── .env.example         # Required env vars
├── Dockerfile
├── railway.toml
├── render.yaml
├── requirements.txt
└── README.md
```

---

## 🔧 Instagram API Setup

> **You'll need a Facebook Developer App to use the Instagram Graph API.**
> Follow these steps in order — it takes about 15–20 minutes.

---

### Step 1 — Convert Your Instagram Account

Your account must be a **Business** or **Creator** account (not a personal account).

1. Open Instagram → **Settings** → **Account**
2. Tap **Switch to Professional Account**
3. Choose **Business** (recommended for API access)
4. Connect it to a **Facebook Page** (required — create one if needed)

---

### Step 2 — Create a Facebook Developer App

1. Go to **https://developers.facebook.com/apps/**
2. Click **Create App**
3. Choose **Business** as the app type
4. Fill in App Name and your email
5. Under **Add Products**, find **Instagram Graph API** and click **Set Up**

---

### Step 3 — Add Required Permissions

In your app dashboard:

1. Go to **App Review → Permissions and Features**
2. Request the following permissions:
   - `instagram_basic`
   - `instagram_manage_comments` — allows reading and replying to comments
   - `instagram_manage_messages` — allows sending DMs _(see limitation below)_
   - `pages_show_list`
   - `pages_read_engagement`

> **⚠️ Note on `instagram_manage_messages`:** Sending proactive DMs to users who have never messaged your business requires Meta to approve your app for this use case. During development, you can only DM users who have previously contacted your business account. Apply for approval via **App Review** once your product is built.

---

### Step 4 — Generate a Long-lived User Access Token

#### 4a. Get a short-lived token

1. Open **https://developers.facebook.com/tools/explorer/**
2. Select your app from the dropdown
3. Click **Generate Access Token**
4. Grant the permissions listed above
5. Copy the token (valid for ~1 hour)

#### 4b. Exchange for a long-lived token (valid 60 days)

```bash
curl -X GET "https://graph.facebook.com/v19.0/oauth/access_token
  ?grant_type=fb_exchange_token
  &client_id=YOUR_APP_ID
  &client_secret=YOUR_APP_SECRET
  &fb_exchange_token=SHORT_LIVED_TOKEN"
```

Save the returned `access_token` to your `.env` file as `INSTAGRAM_ACCESS_TOKEN`.

#### 4c. Refreshing the token (before it expires)

Long-lived tokens expire after **60 days**. Refresh them before expiry:

```bash
curl -X GET "https://graph.facebook.com/v19.0/oauth/access_token
  ?grant_type=fb_exchange_token
  &client_id=YOUR_APP_ID
  &client_secret=YOUR_APP_SECRET
  &fb_exchange_token=YOUR_CURRENT_LONG_LIVED_TOKEN"
```

> **Tip:** Set a calendar reminder every 50 days to refresh your token. Future versions of this tool could automate this.

---

### Step 5 — Get Your Page ID and Instagram Business Account ID

In Graph API Explorer, run:

```
GET /me/accounts
```

Find your page and note the **`id`** field → that's your `FACEBOOK_PAGE_ID`.

Then run:

```
GET /{page-id}?fields=instagram_business_account
```

The returned `id` is your `INSTAGRAM_BUSINESS_ACCOUNT_ID`.

---

### Step 6 — Configure the Webhook

> **Requirement:** Your app must be publicly accessible (use [ngrok](https://ngrok.com) for local dev).

**For local development with ngrok:**
```bash
ngrok http 8000
# Copy the https://xxxxx.ngrok.io URL
```

**In the Facebook Developer dashboard:**

1. Go to your App → **Instagram Graph API → Webhooks**
2. Click **Subscribe to This Object**
3. Set:
   - **Callback URL:** `https://your-domain.com/webhook/instagram`
   - **Verify Token:** same value as your `.env` `WEBHOOK_VERIFY_TOKEN`
4. Click **Verify and Save**
5. Subscribe to the **`comments`** field

---

### Step 7 — Get a Post ID (Media ID)

You need the numeric **Media ID** for each Instagram post you want to track.

**Via Graph API Explorer:**

```
GET /{ig-business-account-id}/media?fields=id,permalink,caption
```

Find your post in the list and copy its `id` value. This is what you enter in the dashboard as **Post ID**.

---

## 🌐 Deployment

### Railway (Recommended)

1. Push your code to GitHub
2. Create a new project at **https://railway.app**
3. Connect your GitHub repo
4. Railway will detect the `railway.toml` and build with the Dockerfile
5. Set environment variables in the Railway dashboard under **Variables**
6. Your app will be live at `https://your-app.up.railway.app`

### Render

1. Push your code to GitHub
2. Create a new **Web Service** at **https://render.com**
3. Connect your GitHub repo — Render will detect `render.yaml`
4. Set environment variables in Render's dashboard
5. Deploy

### Docker (Manual)

```bash
docker build -t instagram-dm-tool .
docker run -d \
  -p 8000:8000 \
  --env-file .env \
  --name instagram-dm-tool \
  instagram-dm-tool
```

---

## 🗂 Database

- Default: **SQLite** (`app.db` in the project root) — no setup required
- For production scale: set `DATABASE_URL` to a **PostgreSQL** connection string (Railway and Render both provide managed Postgres)

---

## 🔒 Security

| Protection | Implementation |
|------------|---------------|
| Webhook signature | `X-Hub-Signature-256` HMAC validation on every POST |
| Secret storage | `.env` file — never committed to git |
| No credential exposure | Frontend only receives non-sensitive data |
| Non-root Docker user | App runs as `app` user inside container |

---

## 📡 API Reference

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/dashboard` | Web dashboard |
| `GET` | `/webhook/instagram` | Webhook verification |
| `POST` | `/webhook/instagram` | Incoming comment events |
| `GET` | `/api/config` | Load saved credentials |
| `POST` | `/api/config` | Save credentials |
| `GET` | `/api/campaigns` | List campaigns |
| `POST` | `/api/campaigns` | Create campaign |
| `GET` | `/api/campaigns/{id}` | Get campaign |
| `PUT` | `/api/campaigns/{id}` | Update campaign |
| `DELETE` | `/api/campaigns/{id}` | Delete campaign |
| `PATCH` | `/api/campaigns/{id}/toggle` | Toggle active/inactive |
| `GET` | `/api/post-preview?post_id=` | Fetch post thumbnail + caption |
| `GET` | `/api/stats` | Dashboard statistics |
| `GET` | `/docs` | Interactive Swagger UI |

---

## ⚠️ Important Limitations

### DM Permission
The `instagram_manage_messages` permission **requires Meta approval** before you can proactively DM users. Without approval, you can only reply to users who have already messaged your business. Apply for the permission through **App Review** once your app is ready.

### Rate Limits
The Instagram Graph API applies rate limits. This tool implements **exponential backoff** (up to 3 retries) when rate limits are hit. Monitor your API usage in the Facebook App Dashboard.

### Webhook Delivery
Facebook delivers webhooks asynchronously. There may be a delay of a few seconds to a few minutes between a user posting a comment and your webhook receiving the event.

### Token Expiry
Long-lived tokens expire after **60 days**. Set up a reminder to refresh your token before it expires, or your automations will stop firing.

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

## 📄 License

MIT License — use freely, commercially or otherwise.
