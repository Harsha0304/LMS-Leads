import { test, expect } from "@playwright/test";

test.describe("Bizentrix LMS End-to-End Workflows", () => {
  test("Scenario 1 & 2: Admin login, workspace switch, lead creation, activity & pipeline view", async ({ page }) => {
    await page.goto("/login");
    await page.getByPlaceholder("you@company.com").fill("admin@bizentrix.com");
    await page.getByPlaceholder("Enter password").fill("Bizentrix@2026!");
    await page.getByRole("button", { name: /sign in/i }).click();

    await expect(page.getByText("Executive CRM Dashboard")).toBeVisible({ timeout: 15000 });

    // Navigate to Leads
    await page.getByRole("menuitem", { name: /leads/i }).click();
    await expect(page.getByText(/Leads —/i)).toBeVisible();

    // Open New Lead modal and create lead
    await page.getByRole("button", { name: /new lead/i }).click();
    await page.getByPlaceholder("Dr. Arjun Patel").fill("E2E Playwright Hospital");
    await page.getByPlaceholder("+919820112233").fill("+919811220099");
    await page.getByRole("button", { name: /create lead/i }).click();
    await expect(page.getByText("E2E Playwright Hospital")).toBeVisible();

    // Open Lead Detail, log activity, and check Kanban
    await page.getByText("E2E Playwright Hospital").click();
    await expect(page.getByText("Overview")).toBeVisible();
    await page.getByRole("tab", { name: /activities/i }).click();
    await page.getByRole("button", { name: /log activity/i }).click();
    await page.getByPlaceholder("Discovery call with hospital director").fill("E2E Call Logged");
    await page.getByRole("button", { name: /save activity/i }).click();
    await expect(page.getByText("E2E Call Logged")).toBeVisible();

    await page.getByRole("menuitem", { name: /kanban pipeline/i }).click();
    await expect(page.getByText(/Pipeline Kanban/i)).toBeVisible();
  });

  test("Scenario 4: Public lead capture form submission", async ({ page, request }) => {
    // Login via API to fetch a valid project public_key
    const loginRes = await request.post("/api/v1/auth/login/", {
      data: { email: "admin@bizentrix.com", password: "Bizentrix@2026!" },
    });
    const { access } = await loginRes.json();
    const projRes = await request.get("/api/v1/projects/", {
      headers: { Authorization: `Bearer ${access}` },
    });
    const projJson = await projRes.json();
    const publicKey = projJson.results[0].public_key;

    await page.goto(`/forms/${publicKey}?utm_source=google&utm_medium=cpc&utm_campaign=e2e_test`);
    await page.getByPlaceholder("Your full name").fill("Public Web Lead");
    await page.getByPlaceholder("+91 98XXXXXXXX").fill("+919877665544");
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: /submit inquiry/i }).click();
    await expect(page.getByText(/Thank you for your inquiry/i)).toBeVisible();
  });

  test("Scenario 5: Cross-organization isolation check via API", async ({ request }) => {
    const bizLogin = await request.post("/api/v1/auth/login/", {
      data: { email: "admin@bizentrix.com", password: "Bizentrix@2026!" },
    });
    const bizAccess = (await bizLogin.json()).access;
    const bizLeads = await request.get("/api/v1/leads/", {
      headers: { Authorization: `Bearer ${bizAccess}` },
    });
    const firstBizLeadId = (await bizLeads.json()).results[0].id;

    // Login as Cafe Power Point Admin (Org B)
    const cppLogin = await request.post("/api/v1/auth/login/", {
      data: { email: "admin@cafepowerpoint.com", password: "DemoUser@2026!" },
    });
    const cppAccess = (await cppLogin.json()).access;

    const crossResp = await request.get(`/api/v1/leads/${firstBizLeadId}/`, {
      headers: { Authorization: `Bearer ${cppAccess}` },
    });
    expect(crossResp.status()).toBe(404);
  });
});
