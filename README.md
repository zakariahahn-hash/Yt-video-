# Free Auto Documentary Video Agent (₹0 Setup)

Ye complete starter repository **₹0 investment** mein roz khud:
1. **Google Trends India / Wikipedia** se topic uthata hai (ya tumhara custom topic leta hai)
2. **Gemini API (Free Tier)** se Vox / Evidence-Board style Hindi documentary script + beat table banata hai
3. **Wikimedia Commons API (Free)** se real archival photos + license credits fetch karta hai
4. **Edge-TTS (Free)** se Hindi narration (`hi-IN-MadhurNeural`) generate karta hai
5. **Playwright + HTML/CSS + FFmpeg** se smooth Ken Burns animated **16:9 YouTube** aur **9:16 Reels/Shorts** MP4 render karta hai
6. **GitHub Actions** par cloud mein free run hota hai (mobile browser se bhi chala sakte ho!)

---

## Step-by-Step ₹0 Setup (Mobile ya PC par)

### Step 1: Free GitHub Repo Banao
1. [github.com](https://github.com) par free account banao aur ek **New Repository** create karo (e.g., `auto-doc-agent`).
2. Is ZIP ki saari files (`.github/workflows/daily_doc_agent.yml`, `agent.py`, `scene_template.html`, `uploader.py`, `requirements.txt`, `README.md`) us repo mein upload kar do.

### Step 2: Free Gemini API Key Lo (No Credit Card)
1. [aistudio.google.com](https://aistudio.google.com) par jao aur **Get API Key -> Create API Key** par click karo.
2. Apne GitHub repo mein jao: **Settings -> Secrets and variables -> Actions -> New repository secret**.
3. Name: `GEMINI_API_KEY` | Secret: apni Gemini API key paste karo aur Save karo.

### Step 3: Pehla Test Video Run Karo!
1. GitHub repo mein **Actions** tab kholo -> **Free Auto Documentary Agent** select karo.
2. **Run workflow** par tap karo (chaho toh `topic_override` mein koi topic daal do, ya khali chhod do trending topic ke liye).
3. ~2-3 minute baad run complete hone par neeche **Artifacts** section se `rendered-documentary` ZIP download karo—usme tumhari **16:9 YouTube MP4**, **9:16 Reels/Shorts MP4**, aur **metadata.txt** (Title, Description, Wikimedia credits) ready milegi!

### Step 4: Auto-Upload Kaise Jodein (Optional — Free APIs)
- **YouTube Auto-Upload:** Google Cloud Console mein free project bana kar **YouTube Data API v3** enable karo, OAuth Desktop credentials banao, aur refresh token generate karke GitHub Secrets mein `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` add karo. (Safety ke liye `uploader.py` videos ko `private` upload karta hai taaki tum 10 second mein check karke Public kar sako.)
- **Instagram Reels Auto-Upload:** Apne Instagram Professional/Creator account ko Facebook Page se link karo, Meta Developers portal par free access token lo, aur `IG_ACCESS_TOKEN`, `IG_ACCOUNT_ID`, aur video ka public URL (`PUBLIC_VIDEO_BASE_URL`) set karo.
