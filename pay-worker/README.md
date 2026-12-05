# Coffee payments server

The portfolio is a static site, so it cannot hold the Paystack **secret** key. This Cloudflare
Worker holds it and sends M-Pesa prompts straight to the payer's phone (Paystack `/charge`,
the same call Vumakua ISP makes). Card payments go to Paystack's hosted card page.

## Deploy (once, about five minutes)

1. Create a free Cloudflare account at https://dash.cloudflare.com/sign-up if you don't have one.
2. From this folder:

   ```
   npx wrangler login
   npx wrangler deploy
   npx wrangler secret put PAYSTACK_SECRET_KEY
   ```

   Paste your **live secret key** (starts `sk_live_`) from Paystack > Settings > API Keys when asked.
   It is stored encrypted in Cloudflare and never appears in this repository or on the website.
3. `wrangler deploy` prints the Worker's address, like `https://prof-coffee-pay.<you>.workers.dev`.
   Put it in `assets/js/site.js`: `var PAY_API = "https://prof-coffee-pay.<you>.workers.dev";`
   Then commit and push.

## Test

```
node --test pay-worker/worker.test.mjs
```

To try it from a local preview, add your preview address to `EXTRA_ORIGINS`
(for example `npx wrangler secret put EXTRA_ORIGINS` with `http://127.0.0.1:8817`).
