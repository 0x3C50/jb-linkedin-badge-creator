import json
import random
import string
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread

import inquirer
import requests

access_token = ""
g_server: HTTPServer|None = None


class HttpHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path_split = urllib.parse.urlsplit(self.path)
        if path_split.path != "/callback":
            self.send_error(404, "not found")
            return
        query = {y[0]: y[1] for y in [x.split("=", 1) for x in path_split.query.split("&")]}
        code = query["code"]
        print(code)
        # What's this url? This is an aws serverless function that forwards the request to linkedin's servers
        # Jetbrains made it to hide the client credentials they need to use (the client secret), to prevent full access to their linkedin app
        # The plugin secret comes from the plugin jar and is hardcoded. Technically, this could be used to extract the auth code before sending it back,
        # but the auth code is limited in such a way, that it's basically useless except for identification and creating and modifying the badges.
        resp = requests.post("https://vmnr9qtn83.execute-api.eu-west-2.amazonaws.com/auth", data=json.dumps({
            "grant_type": "authorization_code",
            "code": code
        }), headers={
            "X-Plugin-Secret": "787E338B-36BC-43BA-91D9-8CDDC0BC5D4A",
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json; charset=utf-8"
        })
        if resp.status_code != 200:
            print(f"something went wrong. jetbrains api said: {resp.status_code}")
            print(resp.text)
            self.send_error(500, "oops")
        else:
            global g_server, access_token
            access_token = resp.json()["access_token"]
            self.send_error(200, "OK", "NOT AN ERROR: ok. Authorizaton succeeded, you can close this tab and continue in the terminal")
            # this needs to be in another thread or the lock shits itself
            Thread(target=lambda s: s.shutdown(), args=(g_server,)).start()

products = [
    ("IntelliJ IDEA", "jetbrains-intellij-idea", "intellij-idea"),
    ("CLion", "jetbrains-clion", "clion"),
    ("PyCharm", "jetbrains-pycharm", "pycharm"),
    ("GoLand", "jetbrains-goland", "goland"),
    ("PhpStorm", "jetbrains-phpstorm", "phpstorm"),
    ("Rider", "jetbrains-rider", "rider"),
    ("RustRover", "jetbrains-rustrover-a-ide", "rustrover"),
    ("WebStorm", "jetbrains-webstorm", "webstorm"),
    ("RubyMine", "jetbrains-rubymine", "rubymine")
]

skill_levels = [
    ("level-1", "Level 1"),
    ("level-2", "Level 2"),
    ("level-3-coding", "Level 3 Coding"),
    ("level-3-ai", "Level 3 AI"),
    ("level-3-coding-and-ai", "Level 3 Coding + AI"),
    ("level-4-coding", "Level 4 Coding"),
    ("level-4-ai", "Level 4 AI"),
    ("level-5-coding-and-ai", "Level 5 Coding + AI"),
]

def ask_user():
    q = [
        inquirer.List("product", message="Product?",
                      choices=[x[1] for x in products],
                      hints={x[1]: x[0] for x in products}),
        inquirer.List("skill", message="Skill level?",
                      choices=[x[0] for x in skill_levels],
                      hints={x[0]: x[1] for x in skill_levels})
    ]
    resp = inquirer.prompt(q)
    species = resp["product"]
    full_product = next(filter(lambda x: x[1] == species, products))
    skill_id = f"{full_product[2]}_{resp["skill"]}"
    print(f"You're getting a badge with this ID: {skill_id}")
    return full_product, skill_id

def main():
    print("Authorizing...")
    # linkedin oauth2 url that asks for your login, then forwards a token with the openid, profile and rw_credibilitySignals permissions to localhost:19191 (this device)
    link = "https://www.linkedin.com/oauth/v2/authorization?response_type=code&client_id=78ue55jmgrtzuj&redirect_uri=http%3A%2F%2Flocalhost%3A19191%2Fcallback&state=lolk&enable_extended_login=true&scope=openid+profile+rw_credibilitySignals"
    print(f"open this link: {link}")
    with HTTPServer(("127.0.0.1", 19191), HttpHandler) as x:
        global g_server
        g_server = x
        x.serve_forever()
    global access_token
    print(f"got access token: {access_token}")
    # Linkedin api url to retrieve user data
    print("you are: "+requests.get("https://api.linkedin.com/v2/userinfo", headers={"Authorization": f"Bearer {access_token}"}).json()["name"])

    while True:
        product, skill_id = ask_user()
        external_id = "".join(random.choices(string.ascii_letters, k=8))
        # Linkedin api url to add / modify the badges
        resp = requests.post("https://api.linkedin.com/rest/credibilitySignalV2", data=json.dumps({
            "entityType": "APP",
            "issuer": "JETBRAINS",
            "metadata": json.dumps({"externalId": external_id, "productVanityName": product[1], "capabilityTemplateId": skill_id})
        }), headers={
            "Authorization": f"Bearer {access_token}",
            "LinkedIn-Version": "202604",
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json"
        })
        if resp.status_code != 201:
            print(f"something broke! linkedin said: {resp.status_code}")
            print(resp.text)
        else:
            print("OK, badge created. It's URN is:")
            encoded_urn = resp.headers["Location"].removeprefix("/credibilitySignalV2/")
            print(urllib.parse.unquote(encoded_urn))

if __name__ == "__main__":
    main()
