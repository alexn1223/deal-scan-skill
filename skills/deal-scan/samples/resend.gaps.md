# Could not find: Resend

Three kinds, and they are not the same thing. `not-found` means searched with no match. `blocked` means the source exists and could not be reached. `not-checkable` means no public source of this kind exists for this jurisdiction.

## blocked

**USPTO RESEND mark serial 98034795: registration number, filing date (9 Jun 2023), registration date (14 Jan 2025) and first-use date (4 Jan 2023) as shown on the TSDR status page**

Searched: https://tsdr.uspto.gov/statusview/sn98034795 (read once; repeat fetches by the verifier returned HTTP 403).

**Delaware Division of Corporations entity record for Plus Five Five, Inc. (file number, status)**

Searched: https://icis.corp.delaware.gov/ecorp/entitysearch/namesearch.aspx (HTTP 403).

**OpenCorporates record for Plus Five Five, Inc.**

Searched: https://opencorporates.com/companies?q=plus+five+five (HTTP 403).

**Certificate transparency history for resend.com (earliest certificate)**

Searched: https://crt.sh/?q=resend.com&output=json (HTTP 502, two attempts).

**Product Hunt rankings (#1 and #4) for Taskr and Secret**

Searched: https://www.producthunt.com/products/taskr (HTTP 403).

**LinkedIn profiles of Zeno Rocha, Bu Kinoshita and Jonni Lundy (titles and dates as given there)**

Searched: https://www.linkedin.com/in/jonnilundy (login wall for automated clients).

**GitHub repository creation dates, last-push dates and archived flags for dracula/dracula-theme, zenorocha/clipboard.js, resend/react-email, bukinoshita/taskr and bukinoshita/secret (read once from api.github.com, then HTTP 403 rate limit on re-verification; repo HTML pages show no quotable date or archived banner)**

Searched: https://api.github.com/repos/dracula/dracula-theme; https://api.github.com/repos/zenorocha/clipboard.js; https://api.github.com/repos/resend/react-email; https://api.github.com/repos/bukinoshita/taskr; https://api.github.com/repos/bukinoshita/secret.

**Exact GitHub API figures (react-email 20,042 stars and pushed_at 2026-12-06T00:12:06Z; resend-node 993 stars and pushed_at 2026-12-07T04:50:07Z; org public_repos 102; on the first API page of 100 repos, 71 MIT, 1 GPL-2.0, 28 with no detected licence) were read from api.github.com but could not be re-verified: the unauthenticated API rate limit (60/hour) returned blocked during fetch_verify. Rounded github.com figures are used instead.**

Searched: https://api.github.com/orgs/resend/repos?per_page=100; https://api.github.com/orgs/resend; https://api.github.com/repos/resend/react-email; https://api.github.com/repos/resend/resend-node.

**Scaleway Transactional Email (TEM), France: listed on the German-language European Alternatives page; its own page returned HTTP 403 to automated fetch, so no self-description was quoted and it was not placed in a ring.**

Searched: https://www.scaleway.com/en/transactional-email-tem/; https://www.scaleway.com/fr/transactional-email-tem/; French-language web search: API email transactionnel pour développeurs hébergé en France.

**Sweego (France), surfaced by the French- and German-language searches; its site describes it as a European email and SMS sending platform for developers via API or SMTP. Its quotes verified on the first fetch_verify run, then www.sweego.io refused connections on the re-run, so it was not placed in a ring.**

Searched: https://www.sweego.io/; https://www.sweego.io/fr; https://european-alternatives.eu/de/kategorie/transaktions-e-mail-dienste.

**Loops funding: a $3.2M seed round is reported by Technical.ly; the article returned a Cloudflare challenge (HTTP 403), so the figure is not cited.**

Searched: https://technical.ly/startups/email-tech-startup-loops-raised-3-2m-in-early-stage-funding; web search: Loops.so raises funding round.

**Twilio SendGrid acquisition SEC 8-K exhibit and Sinch Pathwire completion release on GlobeNewswire both returned HTTP 403; the acquisitions are cited from Twilio, Sinch and Thoma Bravo pages instead.**

Searched: https://www.sec.gov/Archives/edgar/data/1447669/000110465919005275/a19-3826_1ex99d1.htm; https://www.globenewswire.com/fr/news-release/2021/12/07/2347638/0/en/Sinch-completes-the-acquisition-of-Pathwire.html.

## not-checkable

**Officers and directors of Plus Five Five, Inc. from the Delaware registry**

Searched: Delaware's public entity search does not publish officers or directors.

**Zeno Rocha's self-description as among the top 20 most active GitHub users at age 22**

Searched: https://zenorocha.com/about (source of the statement); no dated public ranking archive identified.

**Marketing-email (Broadcasts) plan prices by contact count: the pricing page has a Marketing emails toggle, but the contact-tier prices are not in the server-rendered HTML.**

Searched: https://resend.com/pricing (raw HTML via curl, grep for contacts tiers).

**Full named-customer logo list: resend.com/customers carries 165 distinct logo names (e.g. Decathlon, eBay, GitHub, LinkedIn, Warner Bros, Supabase) counted from image alt attributes in raw HTML on 2026-12-07; alt text is stripped by fetch_verify, so the list cannot be quote-verified.**

Searched: https://resend.com/customers (raw HTML, img alt attributes).

**Raycast, Tailwind, Anghami, Paper, Pokedoku mentioning Resend on their own sites: not checked within the fetch budget.**

Searched: .

**Hacker News Algolia hit count for resend.com: read as 76, then 77 minutes later; dropped as not stable enough to verify.**

Searched: https://hn.algolia.com/api/v1/search?query=resend.com.

**Azure Communication Services: its own meta description names APIs, SMS and video and does not name email, so it was not placed in ring 2.**

Searched: https://azure.microsoft.com/en-us/products/communication-services/.

**Local-language search result record. German search (E-Mail API für Entwickler transaktionale E-Mails EU Server Anbieter) surfaced Brevo, Mailjet, Mailgun DE pages, Lettermint, Scaleway TEM, rapidmail, Sweego, EmailConnect, EmailLabs via european-alternatives.eu and europeanpurpose.com. French search (API email transactionnel pour développeurs hébergé en France) surfaced Mailjet, Scaleway TEM, Brevo, Sweego, EngageLab. EmailConnect (inbound email parsing to webhooks) was not placed.**

Searched: https://european-alternatives.eu/de/kategorie/transaktions-e-mail-dienste; https://europeanpurpose.com/de/kategorie/europaeische-transaktions-e-mail-dienste; https://digitiz.fr/meilleures-api-mcp-email/.

## not-found

**SEC EDGAR Form D filings for Plus Five Five, Inc. or Resend**

Searched: https://www.sec.gov/cgi-bin/browse-edgar?company=resend&type=D (No matching companies); https://www.sec.gov/cgi-bin/browse-edgar?company=plus+five+five&type=D (No matching companies); https://www.sec.gov/cgi-bin/browse-edgar?company=plus+five (No matching companies); https://efts.sec.gov/LATEST/search-index?q=%22Plus%20Five%20Five%22&forms=D (0 hits).

**SV Angel's own portfolio page listing Resend**

Searched: https://svangel.com/portfolio (served HTML contains no 'Resend'); https://svangel.com/ (no 'Resend').

**Basecase's own portfolio list including Resend**

Searched: https://basecase.vc/ and its portfolio data file https://basecase.vc/portfolio.js (no 'resend' entry).

**News-outlet coverage of the December 2024 Series A**

Searched: web search: Resend $18 million Series A Andreessen Horowitz December 2024 (results were Resend, a16z and aggregator pages).

**Lead investor of the 2023 seed round**

Searched: https://resend.com/blog/resend-raises-3m-seed-round; https://techcrunch.com/2023/07/18/developer-focused-email-platform-resend-raises-3m/; https://resend.com/handbook/company/how-we-got-here.

**Rounds behind CB Insights' count of 5 rounds (beyond seed and Series A)**

Searched: https://www.cbinsights.com/company/resend/financials (the Series A row is readable without login; other rows are not); https://resend.com/handbook/company/how-we-got-here; https://tracxn.com/d/companies/resend/__YbYT3aYP6TVx8yBNOc10TTaG6NGPu4hRB9R82WzUZF4.

**Employer-side confirmation of Bu Kinoshita's employment at WorkOS (first engineering hire)**

Searched: web search: "Bu Kinoshita" WorkOS; https://workos.com/blog/series-b; GitHub API contributors for workos/workos-node, workos-ruby, workos-python (no bukinoshita entry returned).

**A $500M (or other) valuation for WorkOS at its Series B, as stated in Bu Kinoshita's YC bio**

Searched: https://workos.com/blog/series-b; https://techcrunch.com/2022/06/01/workos-raises-80m-to-add-enterprise-features-like-sso-to-apps/; web search: WorkOS Series B valuation.

**Employer-side confirmation of Zeno Rocha's roles at Globo, Petrobras and Caos! Design (2009-2012)**

Searched: web search limited to liferay.com, liferay.dev, workos.com; globo.com and petrobras.com.br not searched.

**WorkOS-hosted statement of Zeno Rocha's title (VP of Developer Experience); the WorkOS blog page shows his name as author without a title**

Searched: https://workos.com/blog/the-founders-guide-to-developer-led-growth; web search: workos.com blog Zeno Rocha Developer Experience.

**Bu Kinoshita's career history before WorkOS and dates of his WorkOS tenure**

Searched: https://bukinoshita.com; https://api.github.com/users/bukinoshita; https://resend.com/humans/bu-kinoshita; https://www.ycombinator.com/companies/resend.

**Jonni Lundy's career between Liferay (2016-2017 on WeDeploy/Developer Relations) and Resend (Jan 2023)**

Searched: https://jonnilundy.com; https://jonnilundy.com/thoughts/why-i-do-it; https://resend.com/humans/jonni-lundy; web search: "Jonni Lundy" before Resend.

**React Conf 2025 talk by Zeno Rocha: third-party schedule entry with year**

Searched: https://conf.react.dev/ (speaker list shows his name but no year on the cited text; not cited).

**Liveblocks (case-study customer) mentioning Resend on its own site: not found on the one page checked.**

Searched: https://liveblocks.io/docs/products/notifications/email-notifications; https://liveblocks.io/docs/guides/how-to-send-email-notifications-using-resend (HTTP 500).

**Third-party market sizing for an email API / developer email segment specifically: no report with that scope found.**

Searched: web search: email API market size report USD billion; web search: transactional email market size report billion CAGR.

**Customer-country breakdown and customer count: not published on the pages checked.**

Searched: https://resend.com/customers; https://resend.com/pricing; https://resend.com/about; https://resend.com/.

**Y Combinator Winter 2023 batchmates of Resend in email: none identified. Loops (YC Winter 2022) is the email-sending company found on YC, in a different batch. Count of W23 email batchmates found: 0.**

Searched: https://www.ycombinator.com/companies/resend; https://www.ycombinator.com/companies/loops; https://www.ycombinator.com/companies/plunk (404).

**Bird (formerly MessageBird) serves sparkpost.com and publishes a Resend comparison page; the SparkPost acquisition was not verified from a primary page, so Bird was not placed in a ring.**

Searched: https://www.sparkpost.com/; https://bird.com/products/email/vs/resend.md.

**Funding for ring 1 and ring 2 competitors other than Courier was not checked from a verifiable page (Postmark, SendGrid and Mailgun are acquired subsidiaries; Lettermint, Sweego, Plunk, Mailtrap, MailerSend not checked).**

Searched: web search: Loops.so raises funding round; web search: Courier raises Series B.
