/**
 * Kopeyka AI — 1k. Finance Management
 * Vanilla JS interactive features:
 * 1. Accessible mobile navigation drawer
 * 2. Active section highlighting via IntersectionObserver
 * 3. Safe-to-Spend & Budget Utilization interactive simulator
 * 4. Verified-context AI Assistant query demo
 * 5. Progressive scroll reveal & dynamic copyright year
 */

(() => {
  "use strict";

  document.documentElement.classList.add("js-enabled");

  /* ========================================================================
     1. MOBILE NAVIGATION TOGGLE
     ======================================================================== */
  const navToggle = document.getElementById("navToggle");
  const primaryNav = document.getElementById("primaryNav");
  const navLinks = document.querySelectorAll(".nav-link, .nav-cta");

  function closeMobileNav() {
    if (!navToggle || !primaryNav) return;
    primaryNav.classList.remove("is-open");
    navToggle.setAttribute("aria-expanded", "false");
  }

  if (navToggle && primaryNav) {
    navToggle.addEventListener("click", () => {
      const isOpen = primaryNav.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });

    navLinks.forEach((link) => {
      link.addEventListener("click", closeMobileNav);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeMobileNav();
      }
    });
  }

  /* ========================================================================
     2. SCROLL REVEAL & ACTIVE NAV LINK HIGHLIGHTING
     ======================================================================== */
  const revealElements = document.querySelectorAll(".reveal");
  const sections = document.querySelectorAll("main section[id]");

  if ("IntersectionObserver" in window) {
    const revealObserver = new IntersectionObserver(
      (entries, observer) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );

    revealElements.forEach((el) => revealObserver.observe(el));

    const navObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const id = entry.target.getAttribute("id");
            document.querySelectorAll(".nav-link").forEach((link) => {
              link.classList.toggle("active", link.getAttribute("href") === `#${id}`);
            });
          }
        });
      },
      { rootMargin: "-40% 0px -50% 0px" }
    );

    sections.forEach((sec) => navObserver.observe(sec));
  } else {
    revealElements.forEach((el) => el.classList.add("is-visible"));
  }

  /* ========================================================================
     3. INTERACTIVE SAFE-TO-SPEND & BUDGET SIMULATOR
     ======================================================================== */
  const incomeRange = document.getElementById("incomeRange");
  const fixedRange = document.getElementById("fixedRange");
  const variableRange = document.getElementById("variableRange");

  const incomeOut = document.getElementById("incomeOut");
  const fixedOut = document.getElementById("fixedOut");
  const variableOut = document.getElementById("variableOut");

  const safeToSpendVal = document.getElementById("safeToSpendVal");
  const budgetStatusNote = document.getElementById("budgetStatusNote");
  const savingsRateVal = document.getElementById("savingsRateVal");
  const utilizationVal = document.getElementById("utilizationVal");
  const simBarPercent = document.getElementById("simBarPercent");
  const simProgressFill = document.getElementById("simProgressFill");
  const presetButtons = document.querySelectorAll(".preset-btn");

  const PRESETS = {
    "young-adult": { income: 2800, fixed: 1250, variable: 750 },
    student: { income: 900, fixed: 450, variable: 300 },
    "small-biz": { income: 9500, fixed: 4800, variable: 2200 },
  };

  function formatEuro(amount, decimals = 0) {
    return `\u20AC${amount.toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })}`;
  }

  function updateSimulator() {
    if (!incomeRange || !fixedRange || !variableRange) return;

    const income = Number(incomeRange.value);
    const fixed = Number(fixedRange.value);
    const variable = Number(variableRange.value);

    const totalOut = fixed + variable;
    const safeToSpend = income - totalOut;
    const utilization = income > 0 ? (totalOut / income) * 100 : 0;
    const savingsRate = income > 0 ? (safeToSpend / income) * 100 : 0;

    incomeOut.textContent = formatEuro(income);
    fixedOut.textContent = formatEuro(fixed);
    variableOut.textContent = formatEuro(variable);

    safeToSpendVal.textContent = formatEuro(safeToSpend, 2);
    savingsRateVal.textContent = `${savingsRate.toFixed(1)}%`;
    utilizationVal.textContent = `${utilization.toFixed(1)}%`;
    simBarPercent.textContent = `${utilization.toFixed(1)}%`;

    const clampedBar = Math.min(Math.max(utilization, 0), 100);
    simProgressFill.style.width = `${clampedBar}%`;

    if (safeToSpend < 0) {
      budgetStatusNote.textContent = "Warning: Expenses exceed monthly income — cash flow gap detected.";
      simProgressFill.style.background = "#ff6b7a";
    } else if (utilization > 85) {
      budgetStatusNote.textContent = "Tight margin: Over 85% of income is already committed.";
      simProgressFill.style.background = "#f59da6";
    } else {
      budgetStatusNote.textContent = "Healthy surplus after all obligations.";
      simProgressFill.style.background = "var(--accent-blush)";
    }
  }

  if (incomeRange && fixedRange && variableRange) {
    [incomeRange, fixedRange, variableRange].forEach((input) => {
      input.addEventListener("input", () => {
        presetButtons.forEach((b) => b.classList.remove("active"));
        updateSimulator();
      });
    });

    presetButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-preset");
        const preset = PRESETS[key];
        if (!preset) return;

        presetButtons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");

        incomeRange.value = preset.income;
        fixedRange.value = preset.fixed;
        variableRange.value = preset.variable;
        updateSimulator();
      });
    });

    updateSimulator();
  }

  /* ========================================================================
     4. INTERACTIVE AI ASSISTANT DEMO
     ======================================================================== */
  const promptChips = document.querySelectorAll(".prompt-chip");
  const aiDemoForm = document.getElementById("aiDemoForm");
  const aiQuestionInput = document.getElementById("aiQuestionInput");
  const aiAnswerText = document.getElementById("aiAnswerText");

  const AI_RESPONSES = {
    spending:
      "<strong>Verified Facts:</strong> According to your current month records, total expenses are <strong>&euro;1,779.50</strong> across 24 transactions. Top categories: Housing (&euro;850.00, 47.8%), Groceries (&euro;412.50, 23.2%), and Subscriptions (&euro;149.00, 8.4%).<br><br><strong>Suggestion:</strong> Auditing recurring subscriptions could recover ~&euro;35/month toward your emergency savings goal.",
    budgets:
      "<strong>Verified Facts:</strong> You have 4 active monthly budgets. Groceries is at <strong>82.5%</strong> (&euro;412.50 / &euro;500.00), Transport is at <strong>64.0%</strong>, and Dining Out has reached <strong>104.2%</strong> (&euro;12.50 over limit).<br><br><strong>Suggestion:</strong> Consider pausing discretionary Dining Out spending for the rest of the month to stay within your overall target.",
    savings:
      "<strong>Verified Facts:</strong> Your current monthly savings rate is <strong>44.4%</strong> (&euro;1,420.50 net balance on &euro;3,200.00 income), up 4.2% compared to last month.<br><br><strong>Suggestion:</strong> Routing &euro;250/month automatically into a separate reserve after payday protects your surplus from lifestyle creep.",
  };

  function renderAIResponse(htmlText) {
    if (!aiAnswerText) return;
    aiAnswerText.innerHTML = htmlText;
  }

  promptChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      promptChips.forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");

      const queryKey = chip.getAttribute("data-query");
      if (aiQuestionInput) {
        aiQuestionInput.value = chip.textContent.trim();
      }
      renderAIResponse(AI_RESPONSES[queryKey] || AI_RESPONSES.spending);
    });
  });

  if (aiDemoForm && aiQuestionInput) {
    aiDemoForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const q = aiQuestionInput.value.trim().toLowerCase();
      if (!q) return;

      if (q.includes("budget") || q.includes("limit") || q.includes("over")) {
        renderAIResponse(AI_RESPONSES.budgets);
      } else if (q.includes("save") || q.includes("saving") || q.includes("rate")) {
        renderAIResponse(AI_RESPONSES.savings);
      } else if (q.includes("spend") || q.includes("money") || q.includes("expense")) {
        renderAIResponse(AI_RESPONSES.spending);
      } else {
        const escaped = aiQuestionInput.value
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;");
        renderAIResponse(
          `<strong>Verified Context Check for "${escaped}":</strong> Based on your SQLite/MySQL ledger, your net balance is <strong>&euro;1,420.50</strong> with 24 recorded transactions this month and a <strong>44.4%</strong> savings rate.<br><br><strong>Read-Only Note:</strong> Connect your live Kopeyka AI backend (<code>POST /ai/chat</code>) with a Gemini API key to query custom date ranges and categories.`
        );
      }
    });
  }

  /* ========================================================================
     5. DYNAMIC FOOTER YEAR
     ======================================================================== */
  const yearEl = document.getElementById("currentYear");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }
})();
