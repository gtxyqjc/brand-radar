# Brand Radar
- Keep deployment on public GitHub Pages and standard free GitHub Actions runners. Do not add paid services, credentials, scraping workarounds or real-time inventory.
- Preserve configured brands in config/brand-radar-selected.json. Treat its candidate channels as unverified data. Maintain independently reviewed channels in config/sources.json.
- Enable collection only after confirming ownership, public access, automation permission and supported format. Do not invent events, publication dates or source links. Keep test fixtures outside public/.
- Run npm ci, npm test, npm run build and npm run test:e2e before shipping. Check the /brand-radar/ base and hash navigation.
