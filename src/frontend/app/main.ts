import "@ww/themes/theme-belovodye.css";
import "@ww/core/styles.css";
import "@ww/page-templates/styles.css";
import "@/shared/ui/styles/index.css";
import "@/shared/ui/styles/task-mesh.css";

import { setTheme } from "@ww/themes";
import { createApp } from "vue";

import App from "@/app/App.vue";
import { createAppRouter } from "@/app/router";
import { appConfig } from "@/shared/config/env";
import { setupFrontendObservability } from "@/shared/observability";

const app = createApp(App);
const router = createAppRouter();

setTheme("belovodye");
setupFrontendObservability(app, router, appConfig);
app.use(router);
app.mount("#app");
