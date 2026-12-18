# Vendored front-end libraries

This folder contains two third-party libraries **copied locally** instead of
loaded from a public CDN:

- `three/three.module.js` + `three/OrbitControls.js` — [Three.js](https://threejs.org/) v0.160.0 (MIT License)
- `chartjs/chart.umd.js` — [Chart.js](https://www.chartjs.org/) v4.4.4 (MIT License)

**Why vendor instead of using a CDN?** So the dashboard works out of the box
on any network — offline demos, school/corporate wifi that blocks CDN
domains, restricted Docker build environments, etc. — without depending on
`cdn.jsdelivr.net` / `unpkg.com` being reachable at runtime.

To upgrade a library, download the new version's file(s) from npm
(`npm pack three@<version>` / `npm pack chart.js@<version>`) and replace the
files here — no other code changes should be needed as long as the public
API stays the same.
