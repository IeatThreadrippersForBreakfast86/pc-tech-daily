"""Desktop helper: sign in with Google once and print a YouTube OAuth2 refresh token.

Run it on your own computer (not in the cloud):

    python run.py --auth --client-id YOUR_ID --client-secret YOUR_SECRET

It opens a browser window. Sign in with the Google account that owns the
YouTube channel, approve the request, and copy the printed YT_REFRESH_TOKEN
into the GitHub repository secrets.
"""
import argparse
import os

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Get a YouTube OAuth2 refresh token (desktop helper).")
    ap.add_argument("--client-id", default=os.environ.get("YT_CLIENT_ID", ""),
                    help="OAuth client ID from Google Cloud (Desktop app client)")
    ap.add_argument("--client-secret", default=os.environ.get("YT_CLIENT_SECRET", ""),
                    help="OAuth client secret")
    ap.add_argument("--port", type=int, default=0, help="Local port for the sign-in callback (default: pick one)")
    args = ap.parse_args(argv)

    if not args.client_id or not args.client_secret:
        print("Pass --client-id and --client-secret (or set YT_CLIENT_ID and YT_CLIENT_SECRET).")
        return 2

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Missing packages. Run through ./run_local.sh, or: pip install -r requirements.txt")
        return 2

    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": args.client_id,
                "client_secret": args.client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        },
        scopes=SCOPES,
    )
    creds = flow.run_local_server(
        port=args.port,
        access_type="offline",
        prompt="consent",
        authorization_prompt_message=(
            "Sign in with the Google account that owns the YouTube channel.\n"
            "If a browser does not open, paste this URL into one:\n{url}"
        ),
        success_message="Sign-in complete. You can close this tab and go back to the terminal.",
    )

    print("\n=== YouTube OAuth2 values for GitHub Actions secrets ===")
    print("YT_CLIENT_ID     =", args.client_id)
    print("YT_CLIENT_SECRET = (the client secret you passed in)")
    if creds.refresh_token:
        print("YT_REFRESH_TOKEN =", creds.refresh_token)
        print("\nAdd all three under: GitHub repo -> Settings -> Secrets and variables -> Actions -> New repository secret")
        return 0
    print("\nERROR: Google did not return a refresh token.")
    print("Remove the app's access at https://myaccount.google.com/permissions and run this again.")
    return 1
