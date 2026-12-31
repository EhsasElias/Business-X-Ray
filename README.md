# Business X-Ray AI

مساحة مراجعة عربية وإنجليزية للفرق. اجمع صفحة عامة مع كود المشروع وملف بيانات، واكتب السلوك المتوقع. راجع النص قبل الإرسال. لا تظهر نتائج بديلة إذا تعذّر الاتصال بالنموذج.

## تشغيل محلي على Windows

Install Docker Desktop, open PowerShell in the repository and run the following. Omit the first line for preview-only mode. The key stays on your machine. Never commit it or put it in a frontend variable.

```powershell
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('',(Read-Host 'OpenAI API key' -AsSecureString)).Password
docker compose up --build
```

افتح [التطبيق المحلي](http://127.0.0.1:8000)، ثم أنشئ حسابًا ومساحة عمل جديدة واحفظ رمز الاستعادة. من الفحص الذكي اختر المصدر. يمكنك تنزيل [مثال بيانات تجريبية](examples/invoices.csv) ورفعه، ثم إرفاق [متطلبات العمل](examples/rules.txt) كمصدر إضافي. راجع العينة ثم وافق على إرسالها. النتيجة تعتمد على النموذج. يتطلب التحليل حساب API مفعّلًا وتُحتسب تكلفته على صاحب المفتاح.

## Alternative setup

Use Python 3.12 in a clean virtual environment and Node 24. From the repository root, set OPENAI_API_KEY on the server for AI review. XR_MODEL optionally overrides gpt-4.1-mini with a Chat Completions model supporting JSON objects. Set XR_SIGNUP_KEY before allowing anyone else access. Without it anyone who can reach the app can register and spend the configured API budget.

```sh
python -m pip install -r requirements.txt
npm ci
npm run build
python -m unittest discover -s tests -v
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open http://127.0.0.1:8000. This release requires an API server. Opening index.html or using GitHub Pages alone cannot run it. The web build is served from dist/. Use a single server process. Stop the service and copy data/xray.sqlite or back up the mounted /app/data volume before upgrades. Protect backups like the live database.

## How to get useful results

1. Supply only authorized, sanitized material. For public URLs use HTTPS, no query or fragment. Each URL reads one HTML/text response and strips scripts and styles. For JS applications include the relevant components and tests. For rendered views see local sign-in below. No automatic login, automated crawling, active security testing or code execution.
2. Enter a public GitHub repository root URL for a default-branch snapshot. Use a path filter to focus on one journey. For private projects upload selected files or ZIP. Include corresponding tests, CSV or XLSX examples and a short specification. No stored repository credentials. GitHub public API limits apply.
3. Review the exact excerpts, edit or remove sensitive content, and add another source to compare layers. Redaction is best effort. Remove identifiers, credentials and confidential material yourself. The sample, paths and business context are sent to OpenAI in three metered passes. The assistant sends your question and saved findings separately. Full uploads are not archived by the app. Findings including quotes, labels, team activity and separately attached evidence persist in SQLite.
4. Two model reviews examine customer experience and business consistency independently. A third model review can discard candidates. Local validation requires an exact quote and valid source index. It does not generate findings. Lines refer to the edited sample. Confidence is a model estimate. A quote supports investigation but does not prove a defect or loss.
5. Assign an owner and date, log progress, save Testing, then record manual test evidence to mark Verified. Compare the next review in Reports. Missing evidence is not proof of resolution. Use Excel or the browser print dialog for PDF.

## Limits

Local pilot for a trusted team. 10 MB uploads, 40 direct files, 30 MB expanded ZIP, 3,000 entries. Repositories and ZIP entries up to 500 KB per file. Up to 16 selected files and 60,000 characters in total. Multi-file snapshots take up to 9,000 characters per file. Spreadsheets sample four sheets, 300 rows and 30 columns each using cached cell values. Up to 12 prioritized findings per review. Repeat with a narrower path or different files for more coverage. Never interpret a clean sample as an exhaustive audit.

Tests use simulated provider and network responses. Validate live access, account spending limits and data handling before using real projects. See [remaining work](docs/ROADMAP.md).

## Local sign-in and rendered pages on Windows

Stop the running server first. From the project root with the existing Python 3.12 virtual environment, run the following command and enter your **Business X-Ray username** when prompted. The script installs the Playwright Python package, builds Vue and starts one loopback-only server. Use a personal workstation and a trusted, authorized site. No remote or Docker desktop control is provided.

```powershell
powershell.exe -NoProfile -File .\start-guided.ps1
```

Windows tries installed Microsoft Edge, then Google Chrome and finally cached Chromium in a temporary profile. No browser download runs by default. If none are available, append `-InstallChromium` to the launch command to explicitly download the headed browser. Run `npm.cmd ci` when frontend dependencies change.

Open Smart scan → Website. Enter the original public HTTPS URL without query parameters. Preview pauses on common login routes and password/OTP inputs. For a JavaScript-only login, choose **Open browser to sign in** directly. Check the address in the temporary Chromium window. Type credentials and any OTP only into that site's own form. Never paste passwords, cookies or recovery keys into X-Ray.

Return to the original browser tab on the same HTTPS host after sign-in. Navigate to the desired view and wait for it to load, then choose **Continue after login** in X-Ray. Each capture samples selected interface labels and layout counts at 1366 and 390 CSS pixels. Navigate manually and choose **Add current page** for additional pages. The isolated window expires after ten minutes. Close the session when done.

This is a user-directed review of selected rendered views. The browser does not submit business actions, follow every link, confirm successful authentication independently, or test real mobile hardware. Login detection is heuristic. The collector skips form values, cookie storage and table bodies. Labels, alerts and headings can still identify people. Review and remove any sensitive material before consenting to AI analysis. Only the configured local X-Ray user and originating session can request captures. The AI step still requires OPENAI_API_KEY.

For a masked API key prompt, append `-EnableAI` to the Windows command. Existing OPENAI_API_KEY is used if present. Otherwise the prompt reads a key for this server session only. Press Enter to continue with previews only. The launcher does not save the key to disk. A configured key is only validated when a request is made. Never send private HR information without explicit authorization.
