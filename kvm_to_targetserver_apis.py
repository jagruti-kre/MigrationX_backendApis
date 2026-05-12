"""
KVM to Target Server Migration APIs
===================================

1. POST /api/migrate/kvm-to-targetserver - Creates Target Servers from KVM entries
2. POST /api/migrate/update-proxy-targetserver - Updates proxy configurations to use Target Servers


"""

from fastapi import HTTPException
from typing import Dict, Any
import json
import os
import re
from urllib.parse import urlparse


async def convert_kvm_to_target_server(payload: Dict[str, Any]):
    """
    Convert KVM entries to Target Servers in Apigee X
    
    POST /api/migrate/kvm-to-targetserver
    
    Request Payload:
    {
        "apigee_x_config": {
            "apigeex_org_name": "your-org",
            "apigeex_env": "your-env",
            "apigeex_token": "your-token",
            "apigeex_mgmt_url": "https://apigee.googleapis.com/v1/organizations/"
        },
        "kvm_name": "client-target-kvm"  // Optional, defaults to "client-target-kvm"
    }
    
    Response:
    {
        "success": true,
        "kvm_name": "client-target-kvm",
        "total_entries": 5,
        "successful_conversions": 4,
        "failed_conversions": 1,
        "results": [
            {
                "proxy_name": "proxy1",
                "target_server_name": "proxy1",
                "hostname": "api.example.com",
                "port": 443,
                "backend_url": "https://api.example.com/v1",
                "success": true,
                "message": "Target server created successfully"
            }
        ]
    }
    """
    try:
        # Load Apigee X config
        config = payload.get("apigee_x_config")
        if not config:
            # Try to load from Firestore if available (optional)
            # Add your Firestore loading logic here if needed
            pass
        
        if not config:
            raise HTTPException(status_code=400, detail="Apigee X configuration not found")
        
        kvm_name = payload.get("kvm_name", "client-target-kvm")
        
        # Read KVM data from file
        kvm_file = f"data_edge/keyvaluemaps/env/prod/{kvm_name}"
        if not os.path.exists(kvm_file):
            raise HTTPException(status_code=404, detail=f"KVM file not found: {kvm_file}")
        
        with open(kvm_file, 'r') as f:
            kvm_data = json.load(f)
        
        # Initialize Apigee X Migrator
        from migration.apigee_x_migrator import ApigeeXMigrator
        migrator = ApigeeXMigrator(config)
        results = []
        
        # Process each KVM entry
        for entry in kvm_data.get("entry", []):
            proxy_name = entry.get("name")
            value_str = entry.get("value")
            
            if not value_str:
                results.append({
                    "proxy_name": proxy_name,
                    "success": False,
                    "message": "Empty value in KVM entry"
                })
                continue
            
            try:
                value_json = json.loads(value_str)
            except json.JSONDecodeError:
                results.append({
                    "proxy_name": proxy_name,
                    "success": False,
                    "message": "Invalid JSON in KVM value"
                })
                continue
            
            if not isinstance(value_json, dict):
                results.append({
                    "proxy_name": proxy_name,
                    "success": False,
                    "message": "KVM value is not a JSON object"
                })
                continue
            
            backend_url = value_json.get("backendUrl")
            if not backend_url:
                results.append({
                    "proxy_name": proxy_name,
                    "success": False,
                    "message": "Missing backendUrl in KVM entry"
                })
                continue
            
            # Parse URL to extract host and port
            try:
                parsed_url = urlparse(backend_url)
                hostname = parsed_url.hostname
                port = parsed_url.port or (443 if parsed_url.scheme == "https" else 80)
                
                if not hostname:
                    results.append({
                        "proxy_name": proxy_name,
                        "success": False,
                        "message": "Cannot extract hostname from backendUrl"
                    })
                    continue
                
                # Create target server payload
                target_server_payload = {
                    "name": proxy_name,
                    "host": hostname,
                    "port": port,
                    "isEnabled": True
                }
                
                # Create target server directly in Apigee X
                success, message = migrator.create_target_server_direct(target_server_payload)
                
                results.append({
                    "proxy_name": proxy_name,
                    "target_server_name": proxy_name,
                    "hostname": hostname,
                    "port": port,
                    "backend_url": backend_url,
                    "success": success,
                    "message": message
                })
                
            except Exception as e:
                results.append({
                    "proxy_name": proxy_name,
                    "success": False,
                    "message": f"Error processing entry: {str(e)}"
                })
        
        successful_count = sum(1 for r in results if r["success"])
        
        return {
            "success": True,
            "kvm_name": kvm_name,
            "total_entries": len(results),
            "successful_conversions": successful_count,
            "failed_conversions": len(results) - successful_count,
            "results": results
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def update_proxy_with_target_server(payload: Dict[str, Any]):
    """
    Update proxy target endpoints to use Target Servers based on KVM mapping
    
    POST /api/migrate/update-proxy-targetserver
    
    Request Payload:
    {
        "apigee_x_config": {
            "apigeex_org_name": "your-org",
            "apigeex_env": "your-env",
            "apigeex_token": "your-token",
            "apigeex_mgmt_url": "https://apigee.googleapis.com/v1/organizations/"
        },
        "kvm_name": "client-target-kvm",  // Optional, defaults to "client-target-kvm"
        "proxy_names": ["proxy1", "proxy2"],  // Optional: specific proxies to update
        "proxy_folder": "data_edge/proxies"  // Optional: proxy folder path
    }
    
    Response:
    {
        "success": true,
        "kvm_name": "client-target-kvm",
        "total_proxies": 3,
        "successful_updates": 2,
        "failed_updates": 1,
        "proxy_ts_mapping": {
            "proxy1": "proxy1",
            "proxy2": "proxy2"
        },
        "results": [
            {
                "proxy_name": "proxy1",
                "target_server_name": "proxy1",
                "success": true,
                "message": "Updated proxy proxy1 to use target server proxy1"
            }
        ]
    }
    """
    try:
        # Load Apigee X config
        config = payload.get("apigee_x_config")
        if not config:
            # Try to load from Firestore if available (optional)
            # Add your Firestore loading logic here if needed
            pass
        
        if not config:
            raise HTTPException(status_code=400, detail="Apigee X configuration not found")
        
        kvm_name = payload.get("kvm_name", "client-target-kvm")
        proxy_names = payload.get("proxy_names", [])  # Optional: specific proxies to update
        proxy_folder = payload.get("proxy_folder", "data_edge/proxies")
        
        # Read KVM data
        kvm_file = f"data_edge/keyvaluemaps/env/prod/{kvm_name}"
        if not os.path.exists(kvm_file):
            raise HTTPException(status_code=404, detail=f"KVM file not found: {kvm_file}")
        
        with open(kvm_file, 'r') as f:
            kvm_data = json.load(f)
        
        # Build proxy to target server mapping from KVM
        proxy_ts_mapping = {}
        for entry in kvm_data.get("entry", []):
            proxy_name = entry.get("name")
            value_str = entry.get("value")
            
            if value_str:
                try:
                    value_json = json.loads(value_str)
                    if isinstance(value_json, dict) and value_json.get("backendUrl"):
                        proxy_ts_mapping[proxy_name] = proxy_name  # TS name same as proxy name
                except json.JSONDecodeError:
                    continue
        
        if not proxy_ts_mapping:
            raise HTTPException(status_code=400, detail="No valid proxy-to-targetserver mappings found in KVM")
        
        # Filter by specific proxy names if provided
        if proxy_names:
            proxy_ts_mapping = {k: v for k, v in proxy_ts_mapping.items() if k in proxy_names}
        
        results = []
        
        # Update each proxy configuration
        for proxy_name, target_server_name in proxy_ts_mapping.items():
            try:
                # Update proxy XML to use target server
                proxy_path = os.path.join(os.path.abspath(proxy_folder), proxy_name, "apiproxy", "targets", "default.xml")
                
                if not os.path.exists(proxy_path):
                    results.append({
                        "proxy_name": proxy_name,
                        "target_server_name": target_server_name,
                        "success": False,
                        "message": f"Proxy target file not found: {proxy_path}"
                    })
                    continue
                
                # Read file content
                try:
                    with open(proxy_path, "r", encoding="utf-8") as f:
                        content = f.read()
                except Exception as e:
                    results.append({
                        "proxy_name": proxy_name,
                        "target_server_name": target_server_name,
                        "success": False,
                        "message": f"Cannot read proxy file: {e}"
                    })
                    continue
                
                # Update XML content to use LoadBalancer with Server reference
                try:
                    if "<URL>" in content:
                        # Replace <URL> with <LoadBalancer><Server>
                        updated_content = re.sub(
                            r'<URL>.*?</URL>',
                            f'<LoadBalancer>\n      <Server name="{target_server_name}"/>\n    </LoadBalancer>\n    <Path>/api/v1</Path>',
                            content
                        )
                    elif "<LoadBalancer>" in content:
                        # Update existing LoadBalancer
                        updated_content = re.sub(
                            r'<LoadBalancer>.*?</LoadBalancer>\s*<Path>.*?</Path>',
                            f'<LoadBalancer>\n      <Server name="{target_server_name}"/>\n    </LoadBalancer>\n    <Path>/api/v1</Path>',
                            content,
                            flags=re.DOTALL
                        )
                    else:
                        results.append({
                            "proxy_name": proxy_name,
                            "target_server_name": target_server_name,
                            "success": False,
                            "message": f"No URL or LoadBalancer found in {proxy_name} target endpoint"
                        })
                        continue
                    
                    # Write updated content
                    with open(proxy_path, "w", encoding="utf-8") as f:
                        f.write(updated_content)
                    
                    results.append({
                        "proxy_name": proxy_name,
                        "target_server_name": target_server_name,
                        "success": True,
                        "message": f"Updated proxy {proxy_name} to use target server {target_server_name}"
                    })
                    
                except Exception as e:
                    results.append({
                        "proxy_name": proxy_name,
                        "target_server_name": target_server_name,
                        "success": False,
                        "message": f"Error processing proxy {proxy_name}: {e}"
                    })
                
            except Exception as e:
                results.append({
                    "proxy_name": proxy_name,
                    "target_server_name": target_server_name,
                    "success": False,
                    "message": f"Error updating proxy: {str(e)}"
                })
        
        successful_count = sum(1 for r in results if r["success"])
        
        return {
            "success": True,
            "kvm_name": kvm_name,
            "total_proxies": len(results),
            "successful_updates": successful_count,
            "failed_updates": len(results) - successful_count,
            "proxy_ts_mapping": proxy_ts_mapping,
            "results": results
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# FastAPI route definitions (add these to your FastAPI app)
"""
To integrate these APIs into your FastAPI application, add the following routes:

from fastapi import APIRouter
api_router = APIRouter(prefix="/api")

@api_router.post("/migrate/kvm-to-targetserver")
async def kvm_to_targetserver_endpoint(payload: Dict[str, Any]):
    return await convert_kvm_to_target_server(payload)

@api_router.post("/migrate/update-proxy-targetserver")
async def update_proxy_targetserver_endpoint(payload: Dict[str, Any]):
    return await update_proxy_with_target_server(payload)

# Include the router in your FastAPI app
app.include_router(api_router)
"""