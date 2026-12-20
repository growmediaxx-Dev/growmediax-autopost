# GrowMediaX Instagram Auto-Post Bot

Roz subah 10 baje (IST) apne aap:
1. Google Trends India + marketing news (Social Media Today, Search Engine Land, Meta Newsroom) se trend dhoondhta hai
2. Claude AI se headline, 3 points, caption aur hashtags likhwata hai (pichhle 30 topics repeat nahi karta)
3. GrowMediaX ke real logo aur brand colours mein 1080×1350 post design banata hai
4. **Aapse approval maangta hai.** Aapke GitHub app / email par notification aata hai, jisme design aur caption dikhte hain
5. Aap `/approve` likhte ho tabhi Instagram par caption + hashtags ke saath publish hota hai

Sab kuch GitHub Actions par free chalta hai: na n8n, na Telegram, na koi server.

## 🆕 Ready-made posters ki queue (Dec 2026)
`queue/` folder mein GrowMediaX ke 9 ready posters (1080×1350) aur unke captions (`queue/captions.json`) hain.
- Bot roz **pehle queue se ek poster** uthata hai (01 → 09 order mein), caption + 5 hashtags lagakar aapse approval maangta hai.
- 9 din baad queue khatam hote hi bot apne aap **trend dhoondh kar naye posts** banane lagta hai.
- Naye posters jodne ho to: image `queue/` mein daalo aur `captions.json` mein uski entry jodo (image ka naam, topic, caption, max 5 hashtags).
- Instagram ab ek post par **maximum 5 hashtags** allow karta hai, isliye bot ab sirf 5 hashtags lagata hai.

**Free mode (Claude API key ke bina):** `ANTHROPIC_API_KEY` secret mat daalo. Bot sirf `queue/` ke posters post karega. Queue khatam hone par woh ek Issue banake bata dega, tab Claude chat se naye posters + captions banwa kar `queue/` mein daal do. Kharcha: ₹0.

**Agar repo pehle se GitHub par setup hai:** sirf `main.py` replace karo aur poora `queue` folder upload kar do. Baaki kuch nahi badalna.

## Roz ka kaam (sirf 1 comment)
Roz 10 baje GitHub par ek naya **Issue** banega: *"Approve post 2026-12-14-1000: ..."*. Usme post ki image aur poora caption hoga. Neeche comment karo:

| Comment | Kya hoga |
|---|---|
| `/approve` | 1-2 minute mein Instagram par publish ho jayega, aur issue par ✅ aa jayega |
| `/redo` | Naya topic aur naya design banega, aur naya approval request aayega |
| `/reject` | Us din koi post nahi jayegi |

Sirf aap (repo owner) approve kar sakte ho; kisi aur ka comment ignore hoga. Approve na karo to kuch post nahi hoga.

**Phone par:** GitHub app install karo aur Settings → Notifications → Push notifications ON. Approval request turant phone par aa jayega, aur wahi se comment kar sakte ho.

---

## Setup (ek baar, ~30–40 minute)

### Step 1: Instagram ko Business account banao
- Instagram app → Settings → Account type → **Professional (Business)**
- Usse GrowMediaX ke **Facebook Page** se link karo (Page settings → Linked accounts → Instagram)

### Step 2: Meta App + Access Token
1. https://developers.facebook.com par jaao → **Create App** → type **Business**
2. App mein **Instagram Graph API** product add karo
3. **Business Settings → Users → System Users** → ek system user banao (Admin)
4. Usko apni App aur Facebook Page assign karo
5. **Generate Token**, in permissions ke saath:
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management`
   → System user token expire nahi hota, isliye baar-baar badalna nahi padega
6. Instagram User ID nikaalo (browser mein kholo, TOKEN ki jagah apna token):
   `https://graph.facebook.com/v21.0/me/accounts?fields=instagram_business_account&access_token=TOKEN`
   → `instagram_business_account.id` wala number hi **IG_USER_ID** hai

### Step 3: Claude API key
- https://console.anthropic.com → API Keys → Create key (thode credits add karne honge; ek post ka kharcha bahut kam hai)

### Step 4: GitHub repo
1. GitHub par naya **Public** repo banao, jaise `growmediax-autopost`
   (Public isliye, kyunki Instagram ko image ka public link chahiye. Aapki keys Secrets mein safe rehti hain, kisi ko nahi dikhti.)
2. Is folder ki saari files upload karo (`.github` folder bhi)
3. Repo → **Settings → Secrets and variables → Actions → New repository secret**:
   | Name | Value |
   |---|---|
   | `ANTHROPIC_API_KEY` | Claude API key |
   | `IG_USER_ID` | Step 2 wala number |
   | `IG_ACCESS_TOKEN` | Step 2 wala token |

### Step 5: Pehla post test karo
1. Repo ka **Actions** tab kholo → workflows enable karo (agar poochhe)
2. *1 - Create daily post* → **Run workflow**
3. 3–4 minute baad **Issues** tab mein approval request aayega. Image aur caption check karo
4. `/approve` comment karo → Instagram check karo ✅

Bas! Ab roz 10 baje apne aap approval request aayega.

---

## Kuch badalna ho to
- **Time:** `.github/workflows/daily-post.yml` mein `cron` (UTC mein). 10 AM IST = `30 4 * * *`, 7 PM IST = `30 13 * * *`
- **Design:** `template.html` (colours, font, layout)
- **Trend sources:** `main.py` mein `FEEDS`
- **Tone / caption rules / hashtags:** `main.py` mein `BRAND` aur prompt
- **Hinglish caption chahiye:** prompt mein "simple English" ki jagah "Hinglish" likh do

## Agar error aaye
- Actions tab mein fail hua run kholo; error wahi dikh jayega
- `OAuthException` → token ya permissions galat; Step 2 dobara check karo
- `image_url` error → repo Public hai ya nahi, check karo
- Approve ke baad ⚠️ comment aaye → Actions tab mein error dekho, theek karke dobara `/approve` likho
- Instagram ek din mein API se limited posts hi allow karta hai; roz 1 post mein koi dikkat nahi
