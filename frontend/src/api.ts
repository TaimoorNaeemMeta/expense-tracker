// Everything that talks to the web API (SPEC.md section 10) lives here.
// The page never does money maths: amounts go to the API as strings
// ("12.50"), and the API sends back ready-made text like "£12.50".

export const API_URL = "http://127.0.0.1:8000";

export const CATEGORIES = ["food", "transport", "housing", "bills", "fun", "health", "other"];
export const PAYMENTS = ["cash", "card", "bank"];

// The expense object (SPEC.md section 10.1).
export type Expense = {
  id: number;
  date: string;
  amount_pence: number;
  amount_display: string;
  category: string;
  description: string;
  payment: string;
};

// What GET /expenses sends back.
export type ExpenseList = {
  expenses: Expense[];
  count: number;
  total_pence: number;
  total_display: string;
};

// What POST /expenses expects. amount is a string, never a number.
export type NewExpense = {
  amount: string;
  category: string;
  date: string;
  description: string;
  payment: string;
};

// Sends one request and returns the JSON answer.
// If the API says no, throws an Error carrying the API's message.
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_URL + path, options);
  } catch {
    throw new Error("Can't reach the API. Is 'uvicorn api:app --reload' running?");
  }
  const body = await response.json();
  if (!response.ok) {
    // 400 and 404 have a one-line text message (SPEC.md section 10.4).
    // 422 has a list instead, so show a general message for it.
    if (typeof body.detail === "string") {
      throw new Error(body.detail);
    }
    throw new Error("Please check the form.");
  }
  return body as T;
}

export function listExpenses(month: string): Promise<ExpenseList> {
  return request<ExpenseList>("/expenses?month=" + encodeURIComponent(month));
}

export function addExpense(expense: NewExpense): Promise<Expense & { warning: string | null }> {
  return request("/expenses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(expense),
  });
}

export function deleteExpense(id: number): Promise<Expense> {
  return request<Expense>("/expenses/" + id, { method: "DELETE" });
}
