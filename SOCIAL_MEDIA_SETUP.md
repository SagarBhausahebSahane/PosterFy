# PosterFy social media setup

This guide configures the existing developer applications without changing `linkedinpostsai`, POVICA AI, AgriConnect, existing callbacks, or the existing ngrok tunnel. PosterFy stores OAuth tokens only in the authenticated `posterfy` MongoDB database.

## Callback URLs

| Platform | PosterFy callback | Required action |
| --- | --- | --- |
| YouTube | `http://127.0.0.1:8000/api/oauth/youtube/callback` | Add to the existing Google OAuth web client. |
| LinkedIn | `http://127.0.0.1:8000/api/oauth/linkedin/callback` | Add to the existing LinkedIn app; use HTTPS if the app rejects localhost. |
| Instagram | `http://127.0.0.1:8000/api/oauth/instagram/callback` | Add to the existing Meta app; use an approved HTTPS origin for production. |
| Facebook | `http://127.0.0.1:8000/api/oauth/facebook/callback` | Add to the existing Meta app; use an approved HTTPS origin for production. |
| Threads | `http://127.0.0.1:8000/api/oauth/threads/callback` | Add to the Threads/Meta app; public HTTPS callback is pending. |

The inspected `linkedinpostsai` ngrok callbacks remain unchanged (for example, `https://irregular-saddled-ranking.ngrok-free.dev/api/v1/...`). That tunnel serves the reference application and must not be pointed at PosterFy. Use a separately approved HTTPS origin if Meta/Threads production callbacks or public media are required.

## Existing configuration

Select the existing application whose client ID matches the corresponding value already present in `PosterFy/backend/.env`; values were copied from `linkedinpostsai/backend/.env` without exposing secrets. Never copy provider secrets to frontend code or commit `.env` files.

## YouTube / Google

1. Open [Google Cloud Console Credentials](https://console.cloud.google.com/apis/credentials) and select the existing project/client used by `linkedinpostsai`.
2. Under **OAuth 2.0 Client IDs**, add the YouTube callback above to **Authorized redirect URIs**; keep all existing URIs.
3. Confirm YouTube Data API v3 is enabled and the consent screen allows the test account.
4. PosterFy requests `youtube.upload` and `youtube.readonly`, exchanges the code server-side, and stores access/refresh tokens encrypted.
5. Click **Connect YouTube**, complete consent, and verify the account card.

Environment: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REDIRECT_URI`.

## LinkedIn

1. Open [LinkedIn Developer Portal](https://www.linkedin.com/developers/apps) and select the existing app.
2. In **Auth** > **Authorized redirect URLs**, add the LinkedIn callback above.
3. Confirm OpenID Connect and Share on LinkedIn products/scopes: `openid`, `profile`, `w_member_social`.
4. If localhost is rejected, register an approved HTTPS PosterFy callback and set `LINKEDIN_REDIRECT_URI` to exactly that URL.
5. Connect with an approved member; the callback retrieves `/v2/userinfo`.

Environment: `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_API_VERSION`, `LINKEDIN_REDIRECT_URI`.

## Instagram

1. Open [Meta Developers Apps](https://developers.facebook.com/apps/) and select the existing Meta app.
2. In **Instagram API with Instagram Login**, add the Instagram callback above.
3. Confirm Instagram Login permissions `instagram_business_basic` and `instagram_business_content_publish`. PosterFy does not request insights permissions.
4. Add an eligible Instagram professional account as tester/developer and accept the invitation.
5. Set `PUBLIC_MEDIA_BASE_URL` to a real provider-fetchable HTTPS origin before image, carousel, or Reel publishing.
6. Connect and verify the professional username in PosterFy.

Environment: `INSTAGRAM_CLIENT_ID`, `INSTAGRAM_CLIENT_SECRET`, `META_GRAPH_API_VERSION`, `INSTAGRAM_REDIRECT_URI`, `PUBLIC_MEDIA_BASE_URL`.

## Facebook Pages

1. In [Meta Developers Apps](https://developers.facebook.com/apps/), select the existing Meta app.
2. In **Facebook Login** > **Settings**, add the Facebook callback above to **Valid OAuth Redirect URIs**.
3. Confirm only the required Page permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`.
4. Add the Page owner as an app tester/developer while the app is in development mode. The account must administer an eligible Page.
5. Complete consent, choose the Page, and verify its name in PosterFy.
6. For production review, configure Meta's required deauthorization and data-deletion URLs in the developer console and use an approved HTTPS callback. Do not claim production approval until those URLs are registered.

Environment: `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET`, `META_GRAPH_API_VERSION`, `FACEBOOK_REDIRECT_URI`.

PosterFy exposes signed-request handlers for Meta configuration: `POST /api/oauth/meta/deauthorize?platform=facebook|instagram|threads` and `POST /api/oauth/meta/data-deletion?platform=facebook|instagram|threads`. Register the corresponding public HTTPS URLs in Meta's **Deauthorize Callback URL** and **Data Deletion Requests** settings. The handlers verify the app secret before removing the platform's encrypted account record; do not register a local URL for production review.

## Threads

1. Open [Meta Developers Apps](https://developers.facebook.com/apps/) and select the existing Threads app/client. Facebook or Instagram credentials are not assumed to be Threads credentials.
2. Choose **Access the Threads API** and add the Threads callback above for local testing. A public HTTPS callback is pending for production.
3. Request only `threads_basic` and `threads_content_publish`; PosterFy does not request analytics, replies, or inbox permissions.
4. Add a Threads tester under **Roles** / **Testers** and accept the invitation.
5. PosterFy exchanges the short-lived code at `https://graph.threads.net/oauth/access_token`, exchanges it for a long-lived token, refreshes near-expiry tokens through `refresh_access_token`, and verifies `/me?fields=id,username`.
6. Text posts need no public media. Image, video, and carousel posts require `PUBLIC_MEDIA_BASE_URL` with HTTPS and provider-fetchable files.

Environment: `THREADS_APP_ID`, `THREADS_APP_SECRET`, `THREADS_API_VERSION`, `THREADS_REDIRECT_URI`, `PUBLIC_MEDIA_BASE_URL`.

## Verification

1. Start the backend on `127.0.0.1:8000` and frontend on `127.0.0.1:5173`.
2. Open **Accounts** and click one provider at a time. The browser must navigate to the provider; no fetch/XHR follows an external redirect.
3. A provider page or HTTP 200/307 is not a connected account. Complete login/consent only with explicit approval.
4. After callback, verify the account card and `connected_accounts` record. Tokens must remain encrypted.
5. Use mocked tests for publishing and retry. Never publish real content during automated/browser verification.
