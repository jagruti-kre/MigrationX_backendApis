# MigrationX Backend

A FastAPI-based backend tool to migrate Apigee Edge resources to Apigee X (Google Cloud).

---

## What It Does

Reads exported Apigee Edge data from local files and migrates them to Apigee X via REST APIs.

**Supported Resources:**
- API Proxies
- Shared Flows
- Key Value Maps (KVMs)
- Target Servers
- Developers
- Developer Apps
- API Products

---

## Project Structure

```
MigrationX_backend/
├── server.py                        # Main FastAPI server (entry point)
├── cli.py                           # CLI tool for terminal-based migration
├── requirements.txt                 # Python dependencies
├── Dockerfile                       # Docker configuration
├── .env                             # Environment variables
│
├── data_edge/                       # Exported Apigee Edge data (source)
│   ├── proxies/                     # API proxy .zip bundles
│   ├── sharedflows/                 # Shared flow .zip bundles
│   ├── keyvaluemaps/env/prod/       # KVM JSON files
│   ├── targetservers/env/prod/      # Target server JSON files
│   ├── developers/                  # Developer JSON files
│   ├── apps/                        # Developer app JSON files
│   ├── apiproducts/                 # API product JSON files
│   └── kvm_migration_folder/        # Helper proxy for encrypted KVM reading
│
├── kvm_wrapper_proxy/               # Apigee proxy bundle for decrypting encrypted KVMs
│   └── apiproxy/
│       ├── policies/ReadKVM.xml
│       ├── proxies/default.xml
│       ├── resources/jsc/build-response.js
│       └── kvm-wrapper.xml
│
├── migration/                       # Core migration logic
│   ├── apigee_x_migrator.py         # Main migrator (proxies, KVMs, developers, etc.)
│   ├── apigee_edge_client.py        # Apigee Edge HTTP client
│   ├── assessment_engine.py         # Migration readiness assessment
│   ├── dependency_analyzer.py       # Resource dependency analysis
│   ├── transformer.py               # Edge → X format transformer
│   ├── resources.py                 # Low-level Apigee X API calls
│   └── validator.py                 # Post-migration validation
│
├── models/                          # Pydantic data models
│   ├── migration_models.py          # MigrationJob, ValidationReport, DiffResult
│   ├── edge_models.py               # Apigee Edge resource models
│   └── apigee_x_models.py           # Apigee X resource models
│
├── utils/                           # Helper utilities
│   ├── edge_data_parser.py          # Reads and parses data_edge/ files
│   ├── firestore_logger.py          # Logs migration events to Firestore
│   ├── credential_encryption.py     # Encrypts credentials before storage
│   ├── diff_calculator.py           # Compares Edge vs X resources
│   ├── config_loader.py             # Loads YAML/JSON config files
│   └── mock_data.py                 # Mock data generator for testing
│
├── scripts/
│   └── call_kvm_wrapper.py          # Script to call KVM wrapper proxy
│
├── MigrationX_API.postman_collection.json  # Postman collection (all APIs)
├── test_server.py                   # Server endpoint tests
└── test_kvm_direct.py               # KVM file parsing tests
```

---

## Prerequisites

- Python 3.11+
- Apigee Edge exported data in `data_edge/` folder
- Apigee X organization with valid OAuth token

---

## Setup & Run

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Edit `.env` file:
```env
MONGO_URL=none                          # Set MongoDB URL or keep 'none'
DB_NAME=apigee_migration
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
ENABLE_APIGEE_VERIFICATION=false        # Set true to verify credentials on save
```

### 3. Run the Server

```bash
python server.py
```

Server starts at: `http://localhost:8080`

API docs: `http://localhost:8080/docs`

### 4. Run with Docker

```bash
docker build -t migrationx-backend .
docker run -p 8080:8080 --env-file .env migrationx-backend
```

---

## How to Use

### Step 1: Export Data from Apigee Edge

Export your Edge resources and place them in `data_edge/`:

```bash
# Export a KVM
curl -u user@example.com:password \
  "https://api.enterprise.apigee.com/v1/organizations/MY_ORG/environments/prod/keyvaluemaps/MY_KVM" \
  > data_edge/keyvaluemaps/env/prod/MY_KVM

# Export a proxy bundle
curl -u user@example.com:password \
  "https://api.enterprise.apigee.com/v1/organizations/MY_ORG/apis/MY_PROXY/revisions/1?format=bundle" \
  > data_edge/proxies/MY_PROXY.zip

# Export a target server
curl -u user@example.com:password \
  "https://api.enterprise.apigee.com/v1/organizations/MY_ORG/environments/prod/targetservers/MY_TS" \
  > data_edge/targetservers/env/prod/MY_TS
```

### Step 2: Get Apigee X OAuth Token

```bash
gcloud auth print-access-token
```

### Step 3: Migrate Resources via API

```bash
# Migrate a KVM
curl -X POST http://localhost:8080/api/migrate/resource \
  -H "Content-Type: application/json" \
  -d '{
    "resource_type": "kvm",
    "resource_name": "MY_KVM",
    "scope": "env",
    "apigee_x_config": {
      "apigeex_org_name": "MY_GCP_ORG",
      "apigeex_env": "eval",
      "apigeex_token": "YOUR_TOKEN",
      "apigeex_mgmt_url": "https://apigee.googleapis.com/v1/organizations/"
    }
  }'

# Migrate a proxy
curl -X POST http://localhost:8080/api/migrate/resource \
  -H "Content-Type: application/json" \
  -d '{
    "resource_type": "proxy",
    "resource_name": "MY_PROXY",
    "apigee_x_config": {
      "apigeex_org_name": "MY_GCP_ORG",
      "apigeex_env": "eval",
      "apigeex_token": "YOUR_TOKEN",
      "apigeex_mgmt_url": "https://apigee.googleapis.com/v1/organizations/"
    }
  }'
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/` | Root / API info |
| GET | `/api/health` | Health check |
| GET | `/api/edge/summary` | Count of all Edge resources |
| GET | `/api/edge/real-export` | Full Edge data from data_edge/ |
| GET | `/api/edge/assessment` | Migration readiness assessment |
| GET | `/api/dependencies` | Resource dependency graph |
| POST | `/api/assess` | Run assessment with dependency analysis |
| POST | `/api/config/apigee` | Save Apigee Edge or X credentials |
| POST | `/api/config/apigee/users/{email}` | Get saved configs for a user |
| POST | `/api/config/verify` | Verify Apigee X credentials |
| POST | `/api/migrations` | Create a migration job |
| GET | `/api/migrations` | List all migration jobs |
| GET | `/api/migrations/{id}` | Get a migration job |
| POST | `/api/migrations/{id}/start` | Start a migration job |
| GET | `/api/migrations/{id}/progress` | Get migration progress |
| POST | `/api/migrate/resource` | Migrate a single resource |
| POST | `/api/migrate/multi-resource` | Migrate multiple resources |
| POST | `/api/migrate/kvm-to-targetserver` | Convert KVM entries to Target Servers |
| POST | `/api/migrate/update-proxy-targetserver` | Update proxy to use Target Server |
| GET | `/api/migrate/logs` | Get all migration logs |
| POST | `/api/deploy/proxy` | Deploy a proxy |
| POST | `/api/deploy/sharedflow` | Deploy a shared flow |
| POST | `/api/migrate-and-deploy/proxy` | Migrate + deploy proxy in one step |
| POST | `/api/migrate-and-deploy/sharedflow` | Migrate + deploy shared flow in one step |
| POST | `/api/diff/calculate` | Compare Edge vs X resource |
| GET | `/api/mock/edge-export` | Get mock Edge data |
| GET | `/api/mock/resources/{type}` | Get mock resources by type |

---

## KVM Wrapper Proxy

For reading **encrypted KVM values** from Apigee Edge, deploy the wrapper proxy:

```
kvm_wrapper_proxy/apiproxy/
```

1. Zip the `apiproxy` folder
2. Deploy to your Apigee environment
3. Call it to get decrypted values:

```bash
GET https://YOUR_HOST/kvm-wrapper?kvm_name=encrypted_store_1&keys=backend_username,backend_password
```

Response:
```json
{
  "kvm_name": "encrypted_store_1",
  "encrypted": true,
  "values": {
    "backend_username": "admin",
    "backend_password": "decrypted_secret"
  }
}
```

---

## Apigee X Config Fields

| Field | Description |
|-------|-------------|
| `apigeex_org_name` | GCP organization name |
| `apigeex_env` | Target environment (e.g. `eval`, `prod`) |
| `apigeex_token` | OAuth 2.0 Bearer token (`gcloud auth print-access-token`) |
| `apigeex_mgmt_url` | Management URL (default: `https://apigee.googleapis.com/v1/organizations/`) |

---

## Config Priority for Migration

When calling `/api/migrate/resource`, Apigee X config is loaded in this order:

1. **Request body** - `apigee_x_config` field in POST body *(recommended)*
2. **Firestore** - collection `apigee_x_config` (if Firestore is configured)
3. **Error** - 400 if neither is found

---

## Optional Services

| Service | Purpose | Required? |
|---------|---------|-----------|
| MongoDB | Persist migration jobs | No (runs in-memory) |
| Google Firestore | Store configs and logs | No (falls back to memory) |

To enable Firestore, add to `.env`:
```env
GOOGLE_APPLICATION_CREDENTIALS=credentials/firestore-credentials.json
GCP_PROJECT_ID=your-gcp-project-id
```

---

## Testing

```bash
# Test all server endpoints
python test_server.py

# Test KVM file parsing
python test_kvm_direct.py
```

Import `MigrationX_API.postman_collection.json` into Postman for full API testing.

---

## CLI Usage

```bash
# Generate config template
python cli.py generate-config --output migration_config.yaml

# Export from Edge
python cli.py export-edge --config migration_config.yaml --output edge_export.json

# Transform Edge → X format
python cli.py transform --input edge_export.json --output transformed.json

# Import to Apigee X
python cli.py import-x --config migration_config.yaml --input transformed.json

# Full migration in one command
python cli.py full-migrate --config migration_config.yaml
```

---

## Migration Order (Recommended)

To avoid dependency failures, migrate in this order:

1. KVMs
2. Target Servers
3. Shared Flows
4. Developers
5. API Products
6. Proxies
7. Apps

---

## Logs

Migration logs are written to:
- `logs/migration_logs.txt` - local file
- Firestore collection `migration_logs` - if Firestore is configured

---

## License

Internal use only.
