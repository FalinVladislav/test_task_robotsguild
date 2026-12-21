import { test, expect } from "@playwright/test";

test("empty, loading, failure, retry and result", async ({ page }) => {
  let requests = 0;
  await page.route("**/api/meetings/analyze", async route => {
    requests++;
    expect(route.request().postDataJSON()).toEqual({ transcript: "Аня подготовит макет. Релиз в пятницу." });
    await new Promise(resolve => setTimeout(resolve, 400));
    if (requests === 1) {
      await route.fulfill({ status: 503, json: { error: { code: "unavailable", message: "Сервис временно недоступен." } } });
    } else {
      await route.fulfill({ json: { summary: "Релиз в пятницу.", tasks: [{ description: "Подготовить макет", assignees: ["Аня"], deadline: null }] } });
    }
  });
  await page.goto("/");
  const field = page.getByLabel("Текст встречи");
  await expect(field).toHaveCSS("resize", "vertical");
  await expect(page.locator("form")).toHaveCSS("padding", "24px");
  await page.getByRole("button", { name: "Подвести итоги" }).click();
  await expect(page.getByRole("alert")).toHaveText("Вставьте текст встречи. Поле не может быть пустым или содержать только пробелы.");
  expect(requests).toBe(0);
  await field.fill(" \t");
  await page.getByRole("button", { name: "Подвести итоги" }).click();
  await expect(page.getByRole("alert")).toHaveText("Вставьте текст встречи. Поле не может быть пустым или содержать только пробелы.");
  expect(requests).toBe(0);
  await field.fill("Аня подготовит макет. Релиз в пятницу.");
  await page.getByRole("button", { name: "Подвести итоги" }).click();
  await expect(page.getByRole("button", { name: /Анализируем/ })).toBeDisabled();
  await expect(page.getByRole("alert")).toContainText("недоступен");
  await expect(field).toHaveValue("Аня подготовит макет. Релиз в пятницу.");
  await page.getByRole("button", { name: "Повторить" }).click();
  await expect(page.getByRole("heading", { name: "Резюме встречи" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Задачи 1" })).toBeVisible();
  await expect(page.getByText("Подготовить макет", { exact: true })).toBeVisible();
  await expect(page.getByRole("listitem")).toContainText("Аня");
  await expect(page.getByText("null", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("listitem")).not.toContainText("Срок");
  expect(requests).toBe(2);
  await field.fill("Изменили текст.");
  await expect(page.getByText("Здесь появятся итоги")).toBeVisible();
});

test("mobile and empty tasks", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/meetings/analyze", route => route.fulfill({ json: { summary: "Обсудили результаты.", tasks: [] } }));
  await page.goto("/");
  await page.getByRole("button", { name: "Вставить пример" }).click();
  await page.getByRole("button", { name: "Подвести итоги" }).click();
  await expect(page.getByText("По итогам встречи открытых задач нет.")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await expect(page.locator("form")).toHaveCSS("padding", "18px");
});

test("explicit deadline and unknown assignee are rendered correctly", async ({ page }) => {
  await page.route("**/api/meetings/analyze", route => route.fulfill({ json: {
    summary: "Договорились сверить отчёт и отправить договор.",
    tasks: [
      { description: "Сверит отчёт", assignees: ["Маша"], deadline: null },
      { description: "Отправить договор", assignees: [], deadline: "до среды" },
    ],
  } }));
  await page.goto("/");
  await page.getByLabel("Текст встречи").fill("Маша сверит отчёт. До среды отправить договор.");
  await page.getByRole("button", { name: "Подвести итоги" }).click();
  const tasks = page.getByRole("listitem");
  await expect(tasks).toHaveCount(2);
  await expect(tasks.nth(0)).toContainText("Маша");
  await expect(tasks.nth(0)).not.toContainText("Срок");
  await expect(tasks.nth(1)).toContainText("до среды");
  await expect(tasks.nth(1)).not.toContainText("Ответственные");
});

test("all blank variants are rejected without a request", async ({ page }) => {
  let requests = 0;
  await page.route("**/api/meetings/analyze", async route => {
    requests++;
    await route.abort();
  });
  await page.goto("/");
  const field = page.getByLabel("Текст встречи");
  const submit = page.getByRole("button", { name: "Подвести итоги" });
  for (const value of ["", "    ", "\t\n", "\u00a0\u202f", "\u200b\ufeff", "\u200c\u200d\u2060"]) {
    await field.fill(value);
    if (value !== "") {
      await expect(page.getByRole("alert")).toContainText("только пробелы");
      expect(requests).toBe(0);
    }
    await submit.click();
    await expect(page.getByRole("alert")).toContainText("Поле не может быть пустым или содержать только пробелы");
    await expect(field).toHaveAttribute("aria-invalid", "true");
    await expect(page.getByRole("button", { name: "Вставить пример" })).toBeEnabled();
    expect(requests).toBe(0);
  }
  await field.fill("Аня подготовит макет.");
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(field).toHaveAttribute("aria-invalid", "false");
  await field.fill("");
  await expect(page.getByRole("alert")).toContainText("Вставьте текст встречи");
  expect(requests).toBe(0);
});
