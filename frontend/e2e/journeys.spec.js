import { expect, test } from "@playwright/test";

const card = (page, company) => page.locator(".draggable-card", { has: page.locator(".card-company", { hasText: company }) });
const column = (page, label) => page.locator(`section.board-column[aria-label^="${label}"]`);

test("demo visitor can explore the board without signing up", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: /try the demo/i }).click();
  await page.waitForURL("/");

  await expect(page.getByRole("note")).toContainText("demo");
  await expect(page.locator(".draggable-card")).toHaveCount(6);
  await expect(page.locator(".card-fit").first()).toBeVisible(); // seeded analysis

  // Move a card with the menu; the move survives a reload (it was saved)
  await page.getByRole("button", { name: "Actions for Northwind Labs, Backend Engineer" }).click();
  await page.getByRole("menuitem", { name: "Move to Offer" }).click();
  await expect(column(page, "Offer").locator(".card-company", { hasText: "Northwind Labs" })).toBeVisible();
  await page.reload();
  await expect(column(page, "Offer").locator(".card-company", { hasText: "Northwind Labs" })).toBeVisible();

  // Clicking a card body opens it
  await card(page, "Fabrikam").locator(".card-date").click();
  await expect(page).toHaveURL(/\/applications\/\d+\/edit$/);
  await expect(page.getByLabel("Company *")).toHaveValue("Fabrikam");
  await expect(page).toHaveTitle("Edit application · JobTracker");

  // Sign out lives in the account menu, not the bottom nav
  await expect(page.getByRole("button", { name: "Sign Out" })).toHaveCount(0);
  await page.getByRole("button", { name: "Account menu" }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  await page.waitForURL(/\/login/);
  await page.goto("/");
  await page.waitForURL(/\/login/);
});

test("new user: register, add, edit and delete an application, and save a CV", async ({ page }) => {
  const email = `e2e${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("Password123!");
  await page.getByLabel("Confirm Password").fill("Password123!");
  await page.getByRole("button", { name: /create account/i }).click();
  await page.waitForURL("/");

  // Add
  await page.getByRole("button", { name: "Add Application" }).click();
  await page.getByLabel("Company *").fill("Globex");
  await page.getByLabel("Role *").fill("Platform Engineer");
  await page.getByRole("button", { name: "Save Application" }).click();
  await page.waitForURL("/");
  await expect(card(page, "Globex")).toBeVisible();

  // Search finds it, and a miss hides it
  await page.getByRole("searchbox").fill("platform");
  await expect(card(page, "Globex")).toBeVisible();
  await page.getByRole("searchbox").fill("zzz-no-match");
  await expect(card(page, "Globex")).toHaveCount(0);
  await page.getByRole("searchbox").fill("");

  // Edit (form is pre-filled)
  await page.getByRole("button", { name: "Actions for Globex, Platform Engineer" }).click();
  await page.getByRole("menuitem", { name: "Edit" }).click();
  await expect(page.getByLabel("Company *")).toHaveValue("Globex");
  await page.getByLabel("Role *").fill("Staff Platform Engineer");
  await page.getByRole("button", { name: "Save Changes" }).click();
  await page.waitForURL("/");
  await expect(card(page, "Globex").locator(".card-role")).toHaveText("Staff Platform Engineer");

  // CV save, then it is still there after a reload
  await page.goto("/cv");
  await page.locator("#cv-name").fill("E2E Tester");
  await page.locator("#cv-email").fill(email);
  await page.getByRole("button", { name: /save/i }).first().click();
  await page.reload();
  await expect(page.locator("#cv-name")).toHaveValue("E2E Tester");

  // Delete offers Undo; undo brings it back, a second delete sticks
  await page.goto("/");
  const openMenu = () => page.getByRole("button", { name: "Actions for Globex, Staff Platform Engineer" }).click();
  await openMenu();
  await page.getByRole("menuitem", { name: "Delete" }).click();
  await expect(card(page, "Globex")).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(card(page, "Globex")).toBeVisible();
  await openMenu();
  await page.getByRole("menuitem", { name: "Delete" }).click();
  await expect(page.getByRole("button", { name: "Undo" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Undo" })).toHaveCount(0, { timeout: 10_000 });
  await page.reload();
  await expect(card(page, "Globex")).toHaveCount(0);
});

test("wrong password is refused with a visible message", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password", { exact: true }).fill("wrong-password");
  await page.getByRole("button", { name: /sign in|log in/i }).click();
  await expect(page.getByRole("alert")).toContainText("Incorrect email or password");
  await expect(page).toHaveURL(/\/login/);
});

test("unknown pages show a 404 with a way home", async ({ page }) => {
  await page.goto("/this-page-does-not-exist");
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await expect(page).toHaveTitle("Page not found · JobTracker");
  await page.getByRole("link", { name: /back to your board/i }).click();
  await expect(page).toHaveURL(/\/(login)?$/);
});
