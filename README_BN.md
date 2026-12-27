# TCP Bot Web Control — বাংলা গাইড

## কী আছে
- User Sign Up / Login (SQLite-এ password hash করে রাখা হয়)।
- Admin-এর আলাদা Login: public signup দিয়ে কেউ Admin হতে পারবে না।
- Admin Panel-এর URL public menu-তে দেখানো হয় না; `.env`-এর `ADMIN_PANEL_PATH` দিয়ে গোপন URL নির্ধারিত হয়।
- ঐচ্ছিক password-only Quick Key: `.env`-এর `ADMIN_QUICK_KEY` (কমপক্ষে ১৬ অক্ষর) লিখলে Admin login হবে।
- Admin panel থেকে bot process Start / Stop / Restart।
- Main bot, message replies, emote mimic, সব emote packet/command, music commands, voice/TTS এবং welcome message ON/OFF।
- User account enable/disable এবং bot logs দেখা।
- Dashboard-এর control JSON bot process নিজে reload করে; toggle পরিবর্তনে restart লাগে না।

## প্রথমবার চালানো
1. এই ZIP extract করো।
2. `.env.example` কপি করে `.env` নামে রাখো।
3. `.env`-এ `APP_SECRET`-এর জন্য লম্বা random secret, `ADMIN_USERNAME` এবং শক্ত `ADMIN_PASSWORD` দাও (কমপক্ষে ১২ অক্ষর)।
4. বটের account login UID/password `main.py`-তে আগের মতোই আছে; চাইলে নিজের credentials বসাও। Credentials কখনো GitHub/public ZIP-এ দিও না।
5. `python -m pip install -r requirements-web.txt` চালাও।
6. `python webapp.py` চালাও এবং ব্রাউজারে `http://127.0.0.1:5000` খোলো।
7. User হিসেবে `/signup` থেকে account তৈরি করা যাবে। Admin হিসেবে `/login`-এ `.env`-এর Admin username/password অথবা ঐচ্ছিক Quick Key ব্যবহার করো। Admin Panel URL হবে `/<ADMIN_PANEL_PATH>`; এই URL কাউকে দেবে না।

## Public internet-এ deploy
এই Flask built-in server শুধু test/local use-এর জন্য। Public site করতে HTTPS সহ reverse proxy (যেমন Nginx) এবং production WSGI server (যেমন Gunicorn) ব্যবহার করো। `COOKIE_SECURE=1` কেবল HTTPS চালু করার পর সেট করো। `APP_SECRET` ও Admin password গোপন রাখো। একই bot directory-তে web app ও bot চালাতে হবে, কারণ control bridge `bot_control.json` ব্যবহার করে। একাধিক web worker ব্যবহার কোরো না—এখানে process manager single-instance হিসেবে বানানো।

## গুরুত্বপূর্ণ সীমাবদ্ধতা
- Admin Panel-এর Start/Stop একই সার্ভারে `main.py` process চালায়/বন্ধ করে। শুধু static hosting (GitHub Pages ইত্যাদি) দিয়ে bot চালানো যাবে না।
- এই panel safe feature toggles-এর জন্য। Bot-এর mass-spam/ban automation dashboard-এ expose করা হয়নি।
- Bot-এর মূল game/service protocol বা login server-এর live connection এখানে যাচাই করা হয়নি।


## গোপন Admin প্রবেশের নিরাপত্তা
- Admin panel link navigation-এ নেই এবং route `.env` দিয়ে কাস্টম করা যায়; তবে URL গোপন রাখা একা নিরাপত্তা নয়—Admin password/Quick Key অবশ্যই শক্ত রাখবে।
- `ADMIN_QUICK_KEY` ফাঁকা রাখলে password-only login বন্ধ থাকবে। চালু করলে কমপক্ষে ১৬ অক্ষরের ব্যক্তিগত key দাও। ছোট শব্দ/সাধারণ পাসওয়ার্ড ব্যবহার কোরো না।
- অনলাইনে deploy করার আগে `.env` private রাখবে, HTTPS চালু করবে এবং default path বদলাবে।


## প্রতিটি কমান্ড আলাদা ON/OFF
Admin Panel-এর “প্রতিটি কমান্ড আলাদা ON/OFF” অংশে সোর্স কোডে থাকা/মেনুতে দেখানো কমান্ডগুলোর জন্য আলাদা সুইচ আছে। OFF করলে সংশ্লিষ্ট slash command বট চালাবে না। Music ও Emote-এর আলাদা গ্রুপ সুইচও কার্যকর থাকবে। `/on` ও `/off` বটের নিজস্ব জরুরি নিয়ন্ত্রণ হিসেবে পৃথক রাখা হয়েছে।

নোট: `/record` নামে একটি নিয়ন্ত্রণ সুইচ রাখা হয়েছে, কিন্তু মূল বট সোর্সে রেকর্ডিংয়ের কার্যকর কমান্ড/রেকর্ডার পাওয়া যায়নি; তাই রেকর্ডিং নিজে থেকে তৈরি হবে না। রেকর্ডিং ফিচারের নির্দিষ্ট আচরণ/ডেটা-সেভিং যুক্ত করতে হলে সেটির বাস্তব কোড দরকার।

## Railway Deploy (ওয়েব ড্যাশবোর্ড + একই সার্ভারে বট)
1. ZIP Extract করে ফাইলগুলো GitHub repository-তে upload করো ( `.env` কখনো upload করবে না)।
2. Railway-তে New Project → Deploy from GitHub Repo দিয়ে repository select করো।
3. Railway → Variables-এ `.env.example`-এর মানগুলো আলাদা variable হিসেবে সেট করো:
   - `APP_SECRET`: কমপক্ষে ৩২ অক্ষরের random secret
   - `ADMIN_USERNAME`: তোমার Admin username
   - `ADMIN_PASSWORD`: কমপক্ষে ১২ অক্ষরের শক্ত password
   - `ADMIN_QUICK_KEY`: ব্যবহার না করলে ফাঁকা রাখো; ব্যবহার করলে কমপক্ষে ১৬ অক্ষর
   - `ADMIN_PANEL_PATH`: ২০+ অক্ষরের গোপন path, slash ছাড়া
   - `COOKIE_SECURE=1`
4. Deploy করো। Railway `Procfile`/`railway.json` থেকে Gunicorn দিয়ে Flask dashboard চালাবে।
5. Deploy শেষে Railway-এর generated domain খুলে signup/login করো। Admin panel-এর গোপন URL হবে `https://তোমার-domain/তোমার-ADMIN_PANEL_PATH`।
6. Admin panel থেকে Bot Start চাপলে `main.py` একই Railway service-এ চালু হবে।

### গুরুত্বপূর্ণ Railway সীমাবদ্ধতা
- Railway-তে এই প্যাকেজের Python dependency এবং ffmpeg install configuration যোগ করা হয়েছে; কিন্তু গেম/সার্ভিসের login protocol, external network access, voice/music এবং live bot session Railway-তে বাস্তবে পরীক্ষা করা হয়নি।
- Railway deploy সফল হওয়া মানেই game bot login সফল হবে—এমন নিশ্চয়তা নেই।
- Railway redeploy/restart-এ container-এর local filesystem হারিয়ে যেতে পারে। Production ব্যবহারের আগে Railway Volume `/data` যুক্ত করে SQLite database, bot_control.json, log ও runtime state-কে persistent storage-এ নেওয়ার ব্যবস্থা করতে হবে। এই ZIP-এ volume persistence স্বয়ংক্রিয়ভাবে configure করা নেই।
- Dashboard ও bot একই service-এ চালাতে হবে; একাধিক replica/worker চালিও না। Gunicorn worker ১ রাখা হয়েছে।
