# KVM to Target Server conversion APIs
# Add these to your server.py file

@api_router.post("/migrate/kvm-to-targetserver")
async def convert_kvm_to_target_server(payload: Dict[str, Any]):
    """Convert KVM entries to Target Servers in Apigee X"""
    from utils.edge_data_parser import EdgeDataParser
    from urllib.parse import urlparse
    import json
    
    try:
        # Load Apigee X config
        config = payload.get("apigee_x_config")
        if not config:
            if firestore_db_x is not None:
                try:
                    configs_ref = firestore_db_x.collection('apigee_x_config')
                    docs = list(configs_ref.stream())
                    if docs:
                        config_data = docs[0].to_dict()
                        config = {
                            "apigeex_org_name": config_data.get("organization"),
                            "apigeex_env": config_data.get("environment"),
                            "apigeex_token": config_data.get("apigeeOauthToken"),
                            "apigeex_mgmt_url": config_data.get("url", "https://apigee.googleapis.com/v1/organizations/")
                        }
                except Exception:
                    pass
        
        if not config:
            raise HTTPException(status_code=400, detail="Apigee X configuration not found")
        
        kvm_name = payload.get("kvm_name", "client-target-kvm")
        
        # Parse Edge data to get KVM
        parser = EdgeDataParser()
        edge_data = parser.parse_all()
        
        # Find the specific KVM
        target_kvm = None
        for kvm in edge_data.get("kvms", []):
            if kvm.get("name") == kvm_name:
                target_kvm = kvm
                break
        
        if not target_kvm:
            raise HTTPException(status_code=404, detail=f"KVM '{kvm_name}' not found")
        
        migrator = ApigeeXMigrator(config)
        results = []
        
        # Process each KVM entry
        for entry in target_kvm.get("entries", []):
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
                
                # Create target server using existing migrate_target_server method
                result = migrator.migrate_target_server(proxy_name)
                
                results.append({
                    "proxy_name": proxy_name,
                    "target_server_name": proxy_name,
                    "hostname": hostname,
                    "port": port,
                    "backend_url": backend_url,
                    "success": result.get("success", False),
                    "message": result.get("message", "")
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
        logger.error(f"KVM to Target Server conversion failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/migrate/update-proxy-targetserver")
async def update_proxy_with_target_server(payload: Dict[str, Any]):
    """Update proxy target endpoints to use Target Servers based on KVM mapping"""
    from utils.edge_data_parser import EdgeDataParser
    import json
    
    try:
        # Load Apigee X config
        config = payload.get("apigee_x_config")
        if not config:
            if firestore_db_x is not None:
                try:
                    configs_ref = firestore_db_x.collection('apigee_x_config')
                    docs = list(configs_ref.stream())
                    if docs:
                        config_data = docs[0].to_dict()
                        config = {
                            "apigeex_org_name": config_data.get("organization"),
                            "apigeex_env": config_data.get("environment"),
                            "apigeex_token": config_data.get("apigeeOauthToken"),
                            "apigeex_mgmt_url": config_data.get("url", "https://apigee.googleapis.com/v1/organizations/")
                        }
                except Exception:
                    pass
        
        if not config:
            raise HTTPException(status_code=400, detail="Apigee X configuration not found")
        
        kvm_name = payload.get("kvm_name", "client-target-kvm")
        proxy_names = payload.get("proxy_names", [])  # Optional: specific proxies to update
        
        # Parse Edge data
        parser = EdgeDataParser()
        edge_data = parser.parse_all()
        
        # Find the KVM with proxy-to-targetserver mapping
        target_kvm = None
        for kvm in edge_data.get("kvms", []):
            if kvm.get("name") == kvm_name:
                target_kvm = kvm
                break
        
        if not target_kvm:
            raise HTTPException(status_code=404, detail=f"KVM '{kvm_name}' not found")
        
        # Build proxy to target server mapping from KVM
        proxy_ts_mapping = {}
        for entry in target_kvm.get("entries", []):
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
        
        migrator = ApigeeXMigrator(config)
        results = []
        
        # Update each proxy by re-migrating with target server reference
        for proxy_name, target_server_name in proxy_ts_mapping.items():
            try:
                # Re-migrate the proxy which will update it to use target servers
                result = migrator.migrate_proxy(proxy_name)
                
                results.append({
                    "proxy_name": proxy_name,
                    "target_server_name": target_server_name,
                    "success": result.get("success", False),
                    "message": result.get("message", "")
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
        logger.error(f"Proxy target server update failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))