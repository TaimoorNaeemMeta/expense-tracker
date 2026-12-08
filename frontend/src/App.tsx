import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  CATEGORIES,
  PAYMENTS,
  addExpense,
  deleteExpense,
  listExpenses,
} from "./api";
import type { ExpenseList } from "./api";

// Today as "YYYY-MM-DD", using the computer's local date.
function today(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

// "2026-12" -> "December 2026"
function monthName(month: string): string {
  const [year, monthNumber] = month.split("-").map(Number);
  const date = new Date(year, monthNumber - 1, 1);
  return date.toLocaleString("en-GB", { month: "long", year: "numeric" });
}

export default function App() {
  // The form fields.
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState("food");
  const [date, setDate] = useState(today());
  const [description, setDescription] = useState("");
  const [payment, setPayment] = useState("card");

  // Which month the table shows, and what the API sent back for it.
  const [month, setMonth] = useState(today().slice(0, 7));
  const [list, setList] = useState<ExpenseList | null>(null);

  // Messages shown to the user.
  const [error, setError] = useState("");
  const [warning, setWarning] = useState("");

  // Ask the API for the chosen month's expenses.
  async function loadExpenses() {
    try {
      setList(await listExpenses(month));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  // Load the table when the page opens, and again whenever the month changes.
  useEffect(() => {
    loadExpenses();
  }, [month]);

  async function handleAdd(event: FormEvent) {
    event.preventDefault(); // stop the browser reloading the page
    setError("");
    setWarning("");
    try {
      const added = await addExpense({ amount, category, date, description, payment });
      if (added.warning) {
        setWarning(added.warning);
      }
      setAmount("");
      setDescription("");
      await loadExpenses();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function handleDelete(id: number) {
    setError("");
    setWarning("");
    try {
      await deleteExpense(id);
      await loadExpenses();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main>
      <h1>Expense Tracker</h1>

      <h2>Add an expense</h2>
      <form onSubmit={handleAdd}>
        <label>
          Amount (£)
          <input
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="12.50"
            inputMode="decimal"
            required
          />
        </label>
        <label>
          Category
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          Date
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
        </label>
        <label>
          Description
          <input value={description} onChange={(e) => setDescription(e.target.value)} />
        </label>
        <label>
          Payment
          <select value={payment} onChange={(e) => setPayment(e.target.value)}>
            {PAYMENTS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </label>
        <button type="submit">Add</button>
      </form>

      {error && <p className="error">{error}</p>}
      {warning && <p className="warning">{warning}</p>}

      <h2>
        Expenses for{" "}
        <input type="month" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />
      </h2>

      {list && list.count === 0 && <p>No expenses found.</p>}

      {list && list.count > 0 && (
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Category</th>
              <th>Payment</th>
              <th className="amount">Amount</th>
              <th>Description</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {list.expenses.map((expense) => (
              <tr key={expense.id}>
                <td>{expense.date}</td>
                <td>{expense.category}</td>
                <td>{expense.payment}</td>
                <td className="amount">{expense.amount_display}</td>
                <td>{expense.description}</td>
                <td>
                  <button onClick={() => handleDelete(expense.id)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {list && (
        <p className="total">
          Total for {monthName(month)}: {list.total_display}
        </p>
      )}
    </main>
  );
}
