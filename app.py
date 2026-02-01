from flask import Flask, jsonify, request
from flask_cors import CORS
import requests
import os

app = Flask(__name__)
CORS(app)

# KakoBuy API config - token stored as environment variable for security
KAKOBUY_API_BASE = "https://open.kakobuy.com"
KAKOBUY_TOKEN = os.environ.get("KAKOBUY_TOKEN", "")

@app.route('/')
def home():
    return jsonify({"status": "ok", "message": "KakoBuy QC API Proxy"})

@app.route('/qc', methods=['GET'])
def get_qc_photos():
    """
    Proxy QC photo requests to KakoBuy's official API.
    
    Usage: /qc?url=<product_url>
    
    Accepts any product URL:
    - Kakobuy links
    - Taobao links
    - Weidian links
    - 1688 links
    - CNFans, Sugargoo, etc.
    """
    goods_url = request.args.get('url')
    
    if not goods_url:
        return jsonify({"status": "error", "message": "Missing 'url' parameter"}), 400
    
    try:
        # Extract the actual product URL if it's an agent link
        actual_url = extract_product_url(goods_url)
        
        # Call KakoBuy's official API
        api_url = f"{KAKOBUY_API_BASE}/open/pic/qcImage"
        
        payload = {
            "token": KAKOBUY_TOKEN,
            "goodsUrl": actual_url
        }
        
        response = requests.get(
            api_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=15
        )
        
        data = response.json()
        return jsonify(data)
        
    except requests.exceptions.Timeout:
        return jsonify({"status": "error", "message": "Request timed out"}), 504
    except requests.exceptions.RequestException as e:
        return jsonify({"status": "error", "message": f"Request failed: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": f"Server error: {str(e)}"}), 500


def extract_product_url(url):
    """
    If the user pastes an agent link (Kakobuy, CNFans, Sugargoo, etc.),
    extract the actual product URL from it.
    If it's already a direct link (Taobao, Weidian, 1688), return as-is.
    """
    from urllib.parse import urlparse, parse_qs, unquote
    
    parsed = urlparse(url)
    host = parsed.hostname or ""
    params = parse_qs(parsed.query)
    
    # Direct links - return as-is
    direct_domains = ['item.taobao.com', 'detail.tmall.com', 'weidian.com', 
                      'detail.1688.com', 'taobao.com', 'm.intl.taobao.com']
    for domain in direct_domains:
        if domain in host:
            return url
    
    # Agent links - extract embedded product URL
    url_param_names = ['url', 'goodsUrl', 'goods_url', 'productUrl']
    for param_name in url_param_names:
        if param_name in params:
            return unquote(params[param_name][0])
    
    # Some agents use different param names for the ID
    item_id = None
    platform = None
    
    id_params = ['itemID', 'id', 'itemId', 'item_id', 'nTag']
    for p in id_params:
        if p in params:
            item_id = params[p][0]
            break
    
    platform_params = ['platform', 'source', 'channel']
    for p in platform_params:
        if p in params:
            platform = params[p][0].lower()
            break
    
    # If we found an ID, reconstruct the product URL
    if item_id:
        if platform and 'weidian' in platform:
            return f"https://weidian.com/item.html?itemID={item_id}"
        elif platform and '1688' in platform:
            return f"https://detail.1688.com/offer/{item_id}.html"
        else:
            return f"https://item.taobao.com/item.htm?id={item_id}"
    
    # Fallback - return original URL and let KakoBuy handle it
    return url


@app.route('/health')
def health():
    return jsonify({"status": "healthy"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
