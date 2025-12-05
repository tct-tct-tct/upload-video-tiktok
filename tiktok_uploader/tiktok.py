import time, requests, datetime, hashlib, hmac, random, zlib, json
import requests, zlib, json, time, subprocess, string, secrets, os, sys
from fake_useragent import FakeUserAgentError, UserAgent
from requests_auth_aws_sigv4 import AWSSigV4
from tiktok_uploader.cookies import load_cookies_from_file
from tiktok_uploader.Browser import Browser
from tiktok_uploader.bot_utils import *
from tiktok_uploader import Config, eprint
from dotenv import load_dotenv

load_dotenv()

_UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/68.0.3440.106 Safari/537.36'


def login(login_name: str):
	# Check if login name is already save in file.
	cookies = load_cookies_from_file(f"tiktok_session-{login_name}")
	session_cookie = next((c for c in cookies if c["name"] == 'sessionid'), None)
	session_from_file = session_cookie is not None

	if session_from_file:
		print("Unnecessary login: session already saved!")
		return session_cookie["value"]

	browser = Browser.get()
	response = browser.driver.get(os.getenv("TIKTOK_LOGIN_URL"))

	session_cookies = []
	while not session_cookies:
		for cookie in browser.driver.get_cookies():
			if cookie["name"] in ["sessionid", "tt-target-idc"]:
				if cookie["name"] == "sessionid":
					cookie_name = cookie
				session_cookies.append(cookie)

	# print("Session cookie found: ", session_cookie["value"])
	print("Account successfully saved.")
	browser.save_cookies(f"tiktok_session-{login_name}", session_cookies)
	browser.driver.quit()

	return cookie_name.get('value', '') if cookie_name else ''


def parse_cookies_string(cookies_string):
	"""Parse cookie string to extract sessionid and tt-target-idc"""
	cookies_dict = {}
	cookie_pairs = cookies_string.split(';')
	
	for pair in cookie_pairs:
		pair = pair.strip()
		if '=' in pair:
			key, value = pair.split('=', 1)
			cookies_dict[key.strip()] = value.strip()
	
	return cookies_dict


def get_current_username(session):
	"""Get the username of the currently logged in user"""
	try:
		# Try API endpoints only
		api_endpoints = [
			"https://www.tiktok.com/api/user/detail/",
			"https://www.tiktok.com/passport/web/account/info/",
		]
		
		for url in api_endpoints:
			try:
				r = session.get(url, timeout=5)
				if r.status_code == 200:
					data = r.json()
					# Try different response structures
					if "userInfo" in data and "user" in data["userInfo"]:
						username = data["userInfo"]["user"].get("uniqueId", "")
						if username:
							print(f"[+] Found username from API: {username}")
							return username
					elif "data" in data and "user" in data["data"]:
						username = data["data"]["user"].get("uniqueId", "") or data["data"]["user"].get("unique_id", "")
						if username:
							print(f"[+] Found username from API: {username}")
							return username
			except Exception:
				continue
				
	except Exception as e:
		print(f"[-] Failed to get username: {str(e)}")
	return ""


def upload_video(cookies_string, video, title, schedule_time=0, allow_comment=1, allow_duet=0, allow_stitch=0, visibility_type=0, brand_organic_type=0, branded_content_type=0, ai_label=0, proxy=None):
	try:
		user_agent = UserAgent().random
	except FakeUserAgentError:
		user_agent = _UA

	# Parse cookies from string
	cookies_dict = parse_cookies_string(cookies_string)
	session_id = cookies_dict.get('sessionid')
	dc_id = cookies_dict.get('tt-target-idc') or cookies_dict.get('tt_target_idc')
	
	if not session_id:
		eprint("No sessionid found in cookies string")
		return False
	if not dc_id:
		dc_id = "useast2a"
	
	# Parameter validation
	if schedule_time and (schedule_time > 864000 or schedule_time < 900):
		print("[-] Cannot schedule video in more than 10 days or less than 20 minutes")
		return False
	if len(title) > 2200:
		print("[-] The title has to be less than 2200 characters")
		return False
	if schedule_time != 0 and visibility_type == 1:
		print("[-] Private videos cannot be uploaded with schedule")
		return False

	# Creating Session
	session = requests.Session()
	
	# Set cookies from the cookies string
	for cookie_name, cookie_value in cookies_dict.items():
		session.cookies.set(cookie_name, cookie_value, domain=".tiktok.com")
	
	session.verify = True
	session.headers.update({
		'User-Agent': user_agent,
		'Accept': 'application/json, text/plain, */*',
	})

	# Setting proxy if provided
	if proxy:
		session.proxies = {"http": proxy, "https": proxy}

	# Get current user's username for share URL
	username = get_current_username(session)
	if not username:
		print("[-] Warning: Could not retrieve username, share URL will be incomplete")

	creation_id = generate_random_string(21, True)
	project_url = f"https://www.tiktok.com/api/v1/web/project/create/?creation_id={creation_id}&type=1&aid=1988"
	r = session.post(project_url)

	if not assert_success(project_url, r):
		return False

	project_id = r.json()["project"]["project_id"]
	video_id, session_key, upload_id, crcs, upload_host, store_uri, video_auth, aws_auth = upload_to_tiktok(video, session)

	url = f"https://{upload_host}/{store_uri}?uploadID={upload_id}&phase=finish&uploadmode=part"
	headers = {"Authorization": video_auth, "Content-Type": "text/plain;charset=UTF-8"}
	data = ",".join([f"{i + 1}:{crcs[i]}" for i in range(len(crcs))])

	r = requests.post(url, headers=headers, data=data, proxies=session.proxies if proxy else None)
	if not assert_success(url, r):
		return False

	url = f"https://www.tiktok.com/top/v1?Action=CommitUploadInner&Version=2020-11-19&SpaceName=tiktok"
	data = '{"SessionKey":"' + session_key + '","Functions":[{"name":"GetMeta"}]}'

	r = session.post(url, auth=aws_auth, data=data)
	if not assert_success(url, r):
		return False

	url = "https://www.tiktok.com"
	r = session.head(url, headers={"user-agent": user_agent})
	if not assert_success(url, r):
		return False

	markup_text, text_extra = convert_tags(title, session)

	data = {
		"post_common_info": {
			"creation_id": creation_id,
			"enter_post_page_from": 1,
			"post_type": 3
		},
		"feature_common_info_list": [{
			"geofencing_regions": [],
			"playlist_name": "",
			"playlist_id": "",
			"tcm_params": "{\"commerce_toggle_info\":{}}",
			"sound_exemption": 0,
			"anchors": [],
			"vedit_common_info": {"draft": "", "video_id": video_id},
			"privacy_setting_info": {
				"visibility_type": 0,
				"allow_duet": 1,
				"allow_stitch": 1,
				"allow_comment": 1
			}
		}],
		"single_post_req_list": [{
			"batch_index": 0,
			"video_id": video_id,
			"is_long_video": 0,
			"single_post_feature_info": {
				"text": title,
				"text_extra": text_extra,
				"markup_text": title,
				"music_info": {},
				"poster_delay": 0,
			}
		}]
	}

	# Add schedule_time if provided
	if schedule_time > 0:
		data["feature_common_info_list"][0]["schedule_time"] = schedule_time + int(time.time())
	
	uploaded = False
	while True:
		mstoken = session.cookies.get("msToken")
		js_path = os.path.join(os.getcwd(), "tiktok_uploader", "tiktok-signature", "browser.js")
		sig_url = f"https://www.tiktok.com/api/v1/web/project/post/?app_name=tiktok_web&channel=tiktok_web&device_platform=web&aid=1988&msToken={mstoken}"
		signatures = subprocess_jsvmp(js_path, user_agent, sig_url)
		
		if signatures is None:
			print("[-] Failed to generate signatures")
			return False

		try:
			tt_output = json.loads(signatures)["data"]
		except (json.JSONDecodeError, KeyError) as e:
			print(f"[-] Failed to parse signature data: {str(e)}")
			return False

		project_post_dict = {
			"app_name": "tiktok_web",
			"channel": "tiktok_web",
			"device_platform": "web",
			"aid": 1988,
			"msToken": mstoken,
			"X-Bogus": tt_output["x-bogus"],
			"_signature": tt_output["signature"],
		}

		url = f"https://www.tiktok.com/tiktok/web/project/post/v1/"
		headers = {"content-type": "application/json", "user-agent": user_agent}
		r = session.request("POST", url, params=project_post_dict, data=json.dumps(data), headers=headers)
		
		if not assertSuccess(url, r):
			print("[-] Published failed, try later again")
			printError(url, r)
			return {"success": False, "error": "Publish failed"}

		response_data = r.json()
		if response_data["status_code"] == 0:
			print(f"Published successfully {'| Scheduled for ' + str(schedule_time) if schedule_time else ''}")
			
			# Extract data from response
			project_id = response_data.get("project_id", "")
			project_status = response_data.get("project_status", 0)
			
			# Get item_id from single_post_resp_list if available
			item_id = ""
			if "single_post_resp_list" in response_data and len(response_data["single_post_resp_list"]) > 0:
				item_id = response_data["single_post_resp_list"][0].get("item_id", "")
			
			# Build share URL with username
			share_url = ""
			if item_id:
				if username:
					share_url = f"https://www.tiktok.com/@{username}/video/{item_id}"
				else:
					share_url = f"https://www.tiktok.com/@/video/{item_id}"
			
			# Get logid from extra
			logid = ""
			if "extra" in response_data:
				logid = response_data["extra"].get("logid", "")
			
			# Return full response
			return {
				"success": True,
				"message": "Video uploaded successfully",
				"data": {
					"status_code": response_data.get("status_code", 0),
					"status_msg": response_data.get("status_msg", ""),
					"project_id": project_id,
					"project_status": project_status,
					"item_id": item_id,
					"share_url": share_url,
					"title": title,
					"schedule_time": schedule_time,
					"visibility_type": visibility_type,
					"logid": logid
				},
				"tiktok_response": response_data
			}
		else:
			print("[-] Publish failed to Tiktok, trying again...")
			printError(url, r)
			return {"success": False, "error": "TikTok returned error status"}
	
	return {"success": False, "error": "Could not upload video"}

def upload_to_tiktok(video_file_path, session):
	"""Upload video file to TikTok"""
	url = "https://www.tiktok.com/api/v1/video/upload/auth/?aid=1988"
	r = session.get(url)
	if not assert_success(url, r):
		return False

	aws_auth = AWSSigV4(
		"vod",
		region="ap-singapore-1",
		aws_access_key_id=r.json()["video_token_v5"]["access_key_id"],
		aws_secret_access_key=r.json()["video_token_v5"]["secret_acess_key"],
		aws_session_token=r.json()["video_token_v5"]["session_token"],
	)
	
	with open(video_file_path, "rb") as f:
		video_content = f.read()
	file_size = len(video_content)
	
	url = f"https://www.tiktok.com/top/v1?Action=ApplyUploadInner&Version=2020-11-19&SpaceName=tiktok&FileType=video&IsInner=1&FileSize={file_size}&s=g158iqx8434"
	r = session.get(url, auth=aws_auth)
	if not assert_success(url, r):
		return False

	upload_node = r.json()["Result"]["InnerUploadAddress"]["UploadNodes"][0]
	video_id = upload_node["Vid"]
	store_uri = upload_node["StoreInfos"][0]["StoreUri"]
	video_auth = upload_node["StoreInfos"][0]["Auth"]
	upload_host = upload_node["UploadHost"]
	session_key = upload_node["SessionKey"]
	chunk_size = 5242880
	chunks = []
	i = 0
	while i < file_size:
		chunks.append(video_content[i: i + chunk_size])
		i += chunk_size
	crcs = []
	upload_id = str(uuid.uuid4())
	for i in range(len(chunks)):
		chunk = chunks[i]
		crc = crc32(chunk)
		crcs.append(crc)
		url = f"https://{upload_host}/{store_uri}?partNumber={i + 1}&uploadID={upload_id}&phase=transfer"
		headers = {
			"Authorization": video_auth,
			"Content-Type": "application/octet-stream",
			"Content-Disposition": 'attachment; filename="undefined"',
			"Content-Crc32": crc,
		}
		r = session.post(url, headers=headers, data=chunk)

	return video_id, session_key, upload_id, crcs, upload_host, store_uri, video_auth, aws_auth
