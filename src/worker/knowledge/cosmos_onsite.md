# Cosmos (KakaoBank) on-site onboarding knowledge pack

Owner: Youngjin Bak (YJ), Deployment Strategist and program lead for Cosmos.
Scope: everything a Mistral team member needs before and during on-site work at KakaoBank (KKB) in Pangyo.
Last reviewed: 2026-12-04 (YJ review).

## [S1] Program context
- Cosmos is the internal code name for the KakaoBank program: a 2-year strategic partnership to co-develop a domain-specific financial LLM deployed entirely inside KakaoBank's own infrastructure.
- The account is classified "Sensitive". Never share client data, client contact details, or KKB system information outside approved channels.
- Work streams: Program management, Model, Harness, Deployment.
- Pre-sprint (late Nov to Dec 2026) focuses on deploying Forge and MAIS on KKB infrastructure. Sprint 1 starts in January 2027 and runs about 3 months (to mid-April).
- Source: KakaoBank account page and Cosmos - KKB program management page in Notion.

## [S2] Internal channels and trackers
- #ops-cosmos: work in general (daily updates, actions, decisions).
- #onsite-cosmos: on-site discussions and logistics (casual, not strictly work).
- Task management (Notion): https://app.notion.com/p/mistralai/Task-management-4226ba59a7fe80009109c44416a373b6
- Program main page (Notion): https://app.notion.com/p/mistralai/KakaoBank-33e6ba59a7fe81d393f4d239593d70e6
- Team structure and Team schedule pages live under "Cosmos - KKB program management" in Notion.
- Internal Google Drive folder for the account is linked from the KakaoBank Notion page.

## [S3] Reading list for new joiners
Read all four, in this order:
1. Company and industry study: "KakaoBank - strategy & the role of AI (internal deck)": https://docs.google.com/presentation/d/1bw6O9HyKDfumYclk2ghlzfC7xl16viJGdUWx_QzuoIY/edit
2. Kickoff plan: "[KakaoBank x M] Program Kick Off [11/24/2026] - v2.0": https://docs.google.com/presentation/d/19-I5aza6qJBPw6RlUPDZCG1UKaJQ0j8XEcETPzOpLDM/edit
3. Program main page (KakaoBank, Notion), including the "Practical Information" toggle: https://app.notion.com/p/mistralai/KakaoBank-33e6ba59a7fe81d393f4d239593d70e6
4. Task management (Notion): check your tasks and confirm your schedule.
Then also:
- Follow the Slack daily update canvas (running log of daily progress, actions and decisions): https://mistral.enterprise.slack.com/docs/T059QLQ1K2P/F0CK00YMR8T
- Join the "cosmos" group on Granola, and store all your Cosmos meeting notes there.
- Client-side materials and sites are only available on the KKB laptop: you can access them once you get it.
- Ask questions in #ops-cosmos to ramp up: YJ, your work stream team members, or Stan (Stanislas Pesic, Solution Operations Manager) can help.

## [S4] Two laptops: the core security rule
- You work with two laptops that cannot talk to each other. There are exactly two ways to move messages or files between them: KakaoTalk or email. Nothing else (no USB key, no external drive).
- Mistral laptop: for internal Mistral work and communication. It cannot access KKB systems or data.
- KKB laptop: for KKB work. It cannot access anything outside KKB (KKB internal network is not connected to the internet). It never leaves the KKB office.
- Your non-KKB laptop is sealed at the service desk for the whole visit.
- Any other gadget (for example an iPad) is not allowed unless it is pre-registered.

## [S5] Bringing your Mistral laptop into the office (registration)
- You must request it at least 1 day before the visit. If you don't, you will not be able to bring your Mistral laptop in.
- Your KKB laptop stays in the KKB Alpha Dom office, which is separate from the KKB main office and the KKB AI Lab office. For meetings elsewhere, bring your Mistral laptop to work on the go (or at least a good notebook and a pen).
Process confirmed in #ops-cosmos (Dec 2, 2026):
1. Check whether you need to bring your Mistral laptop in.
2. Tell YJ at least one day in advance how many "new" laptops will come in (and their serial numbers if asked).
3. YJ asks KKB (Cosmos team) to register the laptop, at least one day in advance.
4. On arrival, the newcomer goes to the service desk to get the laptop sealed.
5. If the person will be a regular, YJ (or the onboarding buddy) updates the team management sheet.
- Without advance registration the laptop cannot come in.

## [S6] KKB ID, access badge, laptop and seat
There are two kinds of KKB ID:
- Regular ID: access card (badge), KKB laptop, and a seat.
- Temporary: none of the above. A temporary access card is needed for each visit, no KKB laptop, no fixed seat.
- Rule of thumb: get a Regular ID if you will work on-site for more than 1 week and more than 3 days per week, or if you need to access the KKB network directly.
- To request either a Regular or a Temporary ID:
  1. Add your row to the KKB ID request sheet: https://docs.google.com/spreadsheets/d/1UXrO6VhyIs6-V5H5I3yBWDwNBrplanD9xy-BA7FIa8Y/edit?usp=sharing
  2. Tell YJ on Slack, in #onsite-cosmos or by DM. Posting in the channel is fine.
- For a Regular ID, give: your preferred ID (format name.ext.mstr, for example jin.b.mstr; keep it short, you type it at every login), your mobile number and your email.
- The KKB laptop is handed over on arrival once your account information has been shared (prerequisite). It needs your KKB account to work.
- Upon arrival, ask on-site for: your access badge, your KKB laptop, and an HDMI hub if you need one for the monitor.
- Checklist for setup once you got the KKB laptop (send it to users on Slack and make it their checklist, to track the completion):
  - Log in once to each system to activate your account:
  - IAM (password reset): https://iam.kabang.io/common/login
  - Wiki (Confluence): https://wiki.kabang.io/
  - Jira: https://jira.kabang.io/
  - G Suite: https://mail.google.com/a/p.kakaobank.com
  - Open the project Drive folder and confirm access: https://drive.google.com/drive/folders/1uDqGPSiF9odL3XZ8dCqcAtaCADhjy6My
  - Open the project Google Sheet and confirm access: https://docs.google.com/spreadsheets/d/1uFDlVGHzuRQuKRVTbl2Fllarwgytet4qFr3sXlV3d8E/edit?gid=0#gid=0
  - If you see “Can’t access item”, ping @Grace — permissions are being fixed
  - Request calendar access to the KKB members from your KKB G Suite account (Grace shared the email list in the KakaoTalk room); KKB side: please accept access requests from p.kakaobank.com addresses
  - Send your KKB laptop IP address to @Grace in DM (needed for firewall whitelist)
  - Set up Coco (Mattermost): download the installer from the Drive folder above, sign up with your p.kakaobank.com email, server URL: https://ccp.kabang.cloud, then log in once to activate
  - GitLab access: check from https://gitlab.dev.kabang.cloud/groups/ai-core-development/paris, flag it to Grace if it doesn’t work
  - Project Wiki space (COSMOS): https://wiki.kabang.io/spaces/cosmosproject/pages/367041257 — log in to Wiki first so @Zane can grant you permissions
  - Add your English name to your KakaoTalk profile name

## [S7] KakaoTalk (mandatory)
- Install KakaoTalk on your phone and on your Mistral laptop (PC version: https://www.kakaocorp.com/page/service/all).
- Create a KakaoTalk account: it is used for client-facing communication and for file or message transfer to the KKB laptop.
- Add Youngjin Bak (YJ) on KakaoTalk by phone number (+82-10-6231-0123) or with the QR code on the KakaoBank Notion page, and send "hi" to be invited to the chats.

## [S8] Client-side tools (on the KKB laptop)
- Messages and file sharing with the client: KakaoTalk.
- Issue tracker: GitLab (on the client side).
- File sharing on client laptops: Google Drive (KKB side).
- Meeting rooms at KKB: check and book directly in KKB G-Suite (calendar).
- VS Code: installer and setup files in this Google Drive folder (only accessible from the KKB laptop): https://drive.google.com/drive/folders/1uDqGPSiF9odL3XZ8dCqcAtaCADhjy6My
- No coding agent (LLM) is accessible on the KKB laptop as of 2026; Vibe will be available once it is fully deployed (expected by January 2027).
- If you need any specific tool or software on the KKB laptop, ask the bot in #onsite-cosmos so the requirements can be aggregated and discussed.

## [S9] Location and logistics
- KKB site: Alpha Dom Tower (알파돔타워), 6th floor, 152 Pangyoyeok-ro, Bundang-gu, Seongnam-si, Gyeonggi-do (경기 성남시 분당구 판교역로 152). It is right at Pangyo Station.
- Kakao Map link for the site: https://place.map.kakao.com/672363218
- Hotel: Gravity Pangyo (Kakao Map: https://kko.to/eVP3zDt2Uk). Not mandatory, but strongly recommended: Mistral has a deal with the hotel. Always book it by email to reservation@gravityhotel.com (not through Navan), as follows:
  - To: reservation@gravityhotel.com
  - Cc: HR ops, your work stream members, YJ, and april.seo@gravityhotel.com
  - Subject: "Mistral booking request on yymmdd - yymmdd"
  - Content: your name, stay period, with breakfast Y/N (breakfast is KRW 44,000 extra per day), any other special request.
- Be nice to the client: use Kakao services (Kakao Map, KakaoTalk, Kakao Taxi).
- Google Maps has limited walking directions in Korea: use Naver Map or Kakao Map (English available in settings).
- Mistral also has a Seoul office (JustCo, Gangnam) where some team members work.
- Restaurants: see the "Gourmet list" page under Cosmos program management in Notion (Pangyo places, from the KKB team's recommendations). Many restaurants close between 15:00 and 17:00 on weekdays.

## [S10] Travel policy (Mistral Expenses & Travel policy, Aug 2026)
- Book flights through Navan, ideally 3 weeks in advance. The hotel is different: book Gravity Pangyo by email to reservation@gravityhotel.com (cc and template in Location and logistics), not through Navan.
- Validate the relevance of the trip with your manager and share your travel dates before committing costs.
- Flights: economy by default. For transcontinental flights, premium economy is allowed eastward (economy westward), or when total flight time is over 12 h direct or over 16 h with one connection. Business class only if you pay the difference yourself.
- Accommodation: book Gravity Pangyo by email (see [S9]). Manager's permission is required. Long stays (more than 10 days) must stay strictly within Navan policy limits; out-of-policy bookings without a clear rationale and manager approval are declined.
- The hotel and meal tables in the policy list no Korea-specific rate (APAC lists only Singapore). For Korea limits, ask your manager and #ask-navan before booking.
- Personal meals on business trips: expense-based (not per diem), collect receipts and submit in Navan. On long stays (apartment or long-term hotel) the meal budget is 50% of the short-stay amount.
- Client meals: list all attendees on the receipt; be reasonable and ask your manager if in doubt.
- Keep every receipt and submit through Navan. Questions: #ask-navan.
- Source: https://app.notion.com/p/18f6ba59a7fe81c1a120c0c860a157fe

## [S11] IT and security when travelling (IT - Travelling from abroad, HR Home)
- If you travel with Mistral assets, fill the "IT - Travelling Abroad Request Form" (linked from the IT - Travelling from abroad page) before you go.
- South Korea is not on the Protected Mode list nor on the "no asset allowed" list, but the form is required in all cases.
- Mandatory in all countries: use a privacy screen, and keep the VPN (Tailscale) on, on the gw-0 endpoint.
- Do not store sensitive files locally; keep the device with you; never use external storage (USB keys, drives).
- Travel insurance covering accidents is mandatory; for a business trip Mistral pays for it.
- Source: https://app.notion.com/p/28d6ba59a7fe802195a0ea10fc49bad0

## [S12] Mobile data
- A Korean mobile plan with unlimited data is useful on-site, because the KKB network is air-gapped and some KKB rooms allow your own laptop only through phone tethering.
- Mistral's policy caps professional mobile subscriptions (EUR 40 / GBP 50 / USD 75 / SGD 65 per month) with eligibility checked with your manager and IT first. There is no KRW amount: ask your manager and #ask-finance before subscribing.
- You can now use wifi (not yet fully approved as of 12/9). They are hidden, so directly input the login info. SSid: 5G500_2G_34972C, PW: KKBcosmosMstr26!

## [S13] Meeting rhythm (times in KST)
- Daily sync with KKB: weekdays 10:30-11:00.
- Internal daily sync: weekdays 16:30-17:00.
- Weekly sync with KKB: Thursdays 11:00-12:00, Alpha Dom office 6F, room B6.
- Cosmos internal weekly: Wednesdays 11:00-12:00.
- Times can move; the calendar invite is the source of truth. Ask YJ to be added to the invites. YJ confirms any change the day before.
- Daily updates and actions are posted in #ops-cosmos and on the daily update canvas; reply in the thread with your progress.

## [S14] What this bot does not know
- Visa or immigration rules, personal tax or HR contract questions, and any client-internal information.
- For these, ask YJ (Youngjin Bak) or HR, and for expenses #ask-navan.

## [S15] Parking
- KakaoBank (the client) does not provide parking.
- Park at the Pangyo public parking lot, right next to the KKB office and Gravity Pangyo: https://naver.me/FZ277oQY; one caveat is that the parking lot gets full very early, so put a bit of a buffer in terms of time to park there. 
- Parking at Gravity Pangyo: ask YJ first. Mistral has a conditional deal for free parking there, valid only while a Mistral team member is staying at the hotel.
- Parking by month available at Greatz Pangyo (https://map.naver.com/p/entry/place/1010896280?placePath=%2Fhome), this will be the right option.

## [S16] On-site IT issues with KKB laptop: contact service desk first
- Scope: all IT issues on-site: equipment (KKB laptop, monitor, HDMI hub, badge), network/WLAN, client-side tools (i.e. video conferencing).
- Steps:
  1. Contact the service desk first.
  2. In parallel, post in #onsite-cosmos for internal knowledge sharing.
  3. If the service desk does not know, ask which team to contact, then inquire at the contact point they give you.
  4. If still unresolved, share the details and the service desk's answer back to YJ (Youngjin Bak) or the KKB program team (Zane).
