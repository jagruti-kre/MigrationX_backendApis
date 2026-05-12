import requests
import json

def get_kvm_values(mgmt_url, org_name, env, token, kvm_name, keys_list):
    """
    Call KVM wrapper proxy to get decrypted values
    """
    proxy_url = f"{mgmt_url}{org_name}/environments/{env}/apis/kvm-wrapper/revisions/1"
    
    params = {
        "kvm_name": kvm_name,
        "keys": ",".join(keys_list)
    }
    
    headers = {"Authorization": f"Basic {token}"}
    
    response = requests.get(proxy_url, headers=headers, params=params)
    
    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Failed: {response.text}")

if __name__ == "__main__":
    with open("config/app_config.json") as f:
        config = json.load(f)
    
    result = get_kvm_values(
        config["apigee_opdk_mgmt_url"],
        config["apigee_opdk_org_name"],
        config["apigee_opdk_env"],
        config["apigee_opdk_token"],
        "Basic-Auth",
        ["username", "password"]
    )
    
    print(json.dumps(result, indent=2))
