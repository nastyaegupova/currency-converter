"""Tkinter graphical user interface for the BNM Currency Converter."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from currency_converter.models import ConversionResult, RateSet
from currency_converter.service import (
    CurrencyConverterService,
    RateLoadOutcome,
    ServiceOutcome,
    format_unavailable_message,
)

POLL_INTERVAL_MS = 50


class CurrencyConverterApp:
    """Tkinter desktop UI that delegates all logic to CurrencyConverterService."""

    def __init__(
        self,
        root: tk.Tk,
        service: CurrencyConverterService,
        *,
        run_async: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self.root = root
        self.service = service
        self._run_async = run_async or self._default_run_async
        self._queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._active_rates: RateSet | None = None
        self._is_busy = False

        self.root.title("BNM Currency Converter")
        self.root.minsize(480, 360)
        self.root.resizable(True, False)

        self.amount_var = tk.StringVar()
        self.source_var = tk.StringVar()
        self.target_var = tk.StringVar()
        self.result_var = tk.StringVar(value="")
        self.meta_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="Loading BNM exchange rates...")

        self._build_ui()
        self._bind_events()
        self._update_convert_button_state()
        self._poll_queue()
        self._start_load_rates()

    @staticmethod
    def _default_run_async(target: Callable[[], None]) -> None:
        thread = threading.Thread(target=target, daemon=True)
        thread.start()

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=16)
        container.pack(fill=tk.BOTH, expand=True)
        container.columnconfigure(1, weight=1)

        ttk.Label(container, text="Amount:").grid(row=0, column=0, sticky=tk.W, pady=(0, 8))
        self.amount_entry = ttk.Entry(container, textvariable=self.amount_var)
        self.amount_entry.grid(row=0, column=1, columnspan=2, sticky=tk.EW, pady=(0, 8))

        ttk.Label(container, text="From:").grid(row=1, column=0, sticky=tk.W, pady=(0, 8))
        self.source_combo = ttk.Combobox(
            container,
            textvariable=self.source_var,
            state="readonly",
        )
        self.source_combo.grid(row=1, column=1, sticky=tk.EW, pady=(0, 8))

        self.swap_button = ttk.Button(container, text="Swap", command=self._on_swap, width=8)
        self.swap_button.grid(row=1, column=2, rowspan=2, padx=(8, 0), pady=(0, 8))

        ttk.Label(container, text="To:").grid(row=2, column=0, sticky=tk.W, pady=(0, 12))
        self.target_combo = ttk.Combobox(
            container,
            textvariable=self.target_var,
            state="readonly",
        )
        self.target_combo.grid(row=2, column=1, sticky=tk.EW, pady=(0, 12))

        button_frame = ttk.Frame(container)
        button_frame.grid(row=3, column=0, columnspan=3, sticky=tk.EW, pady=(0, 12))
        button_frame.columnconfigure(0, weight=1)

        self.convert_button = ttk.Button(
            button_frame,
            text="Convert",
            command=self._on_convert,
            state=tk.DISABLED,
        )
        self.convert_button.grid(row=0, column=0, sticky=tk.EW)

        self.refresh_button = ttk.Button(
            button_frame,
            text="Refresh Rates",
            command=self._start_load_rates,
        )
        self.refresh_button.grid(row=0, column=1, padx=(8, 0))

        self.status_label = ttk.Label(
            container,
            textvariable=self.status_var,
            foreground="#b00020",
            wraplength=440,
            justify=tk.LEFT,
        )
        self.status_label.grid(row=4, column=0, columnspan=3, sticky=tk.W, pady=(0, 8))

        result_frame = ttk.LabelFrame(container, text="Result", padding=10)
        result_frame.grid(row=5, column=0, columnspan=3, sticky=tk.EW)
        result_frame.columnconfigure(0, weight=1)

        self.result_label = ttk.Label(
            result_frame,
            textvariable=self.result_var,
            font=("TkDefaultFont", 12, "bold"),
            wraplength=420,
        )
        self.result_label.grid(row=0, column=0, sticky=tk.W)

        self.meta_label = ttk.Label(
            result_frame,
            textvariable=self.meta_var,
            wraplength=420,
            justify=tk.LEFT,
        )
        self.meta_label.grid(row=1, column=0, sticky=tk.W, pady=(4, 0))

    def _bind_events(self) -> None:
        self.amount_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.source_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.target_var.trace_add("write", lambda *_: self._update_convert_button_state())
        self.root.bind("<Return>", lambda _event: self._on_return_key())

    def _on_return_key(self) -> None:
        if str(self.convert_button["state"]) != tk.DISABLED:
            self._on_convert()

    def _on_swap(self) -> None:
        src = self.source_var.get()
        dst = self.target_var.get()
        if src or dst:
            self.source_var.set(dst)
            self.target_var.set(src)

    @staticmethod
    def _extract_code(selection: str) -> str:
        return selection.split(" - ", 1)[0].strip()

    def _update_convert_button_state(self) -> None:
        has_amount = bool(self.amount_var.get().strip())
        has_source = bool(self.source_var.get().strip())
        has_target = bool(self.target_var.get().strip())
        if not self._is_busy and has_amount and has_source and has_target:
            self.convert_button.configure(state=tk.NORMAL)
        else:
            self.convert_button.configure(state=tk.DISABLED)

    def _set_busy(self, busy: bool, status_message: str = "") -> None:
        self._is_busy = busy
        self.refresh_button.configure(state=tk.DISABLED if busy else tk.NORMAL)
        if status_message:
            self.status_label.configure(foreground="#333333")
            self.status_var.set(status_message)
        self._update_convert_button_state()

    def _start_load_rates(self) -> None:
        if self._is_busy:
            return
        self._set_busy(True, "Loading BNM exchange rates...")

        def worker() -> None:
            outcome = self.service.load_rates_outcome()
            self._queue.put(("load_outcome", outcome))

        self._run_async(worker)

    def _on_convert(self) -> None:
        if self._is_busy:
            return
        raw_amount = self.amount_var.get()
        source_code = self._extract_code(self.source_var.get())
        target_code = self._extract_code(self.target_var.get())
        active_rates = self._active_rates

        self._set_busy(True, "Converting...")

        def worker() -> None:
            outcome = self.service.convert(
                raw_amount,
                source_code,
                target_code,
                rate_set=active_rates,
            )
            self._queue.put(("convert_outcome", outcome))

        self._run_async(worker)

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                if kind == "load_outcome":
                    self._handle_load_outcome(payload)  # type: ignore[arg-type]
                elif kind == "convert_outcome":
                    self._handle_convert_outcome(payload)  # type: ignore[arg-type]
        except queue.Empty:
            pass
        self.root.after(POLL_INTERVAL_MS, self._poll_queue)

    def _populate_currencies(self, rate_set: RateSet) -> None:
        options = [
            f"{rate.code} - {rate.name}"
            for rate in sorted(rate_set.rates.values(), key=lambda r: r.code)
        ]
        prev_src = self._extract_code(self.source_var.get())
        prev_dst = self._extract_code(self.target_var.get())

        self.source_combo["values"] = options
        self.target_combo["values"] = options

        code_to_option = {self._extract_code(opt): opt for opt in options}
        if prev_src in code_to_option:
            self.source_var.set(code_to_option[prev_src])
        elif "EUR" in code_to_option:
            self.source_var.set(code_to_option["EUR"])
        elif options:
            self.source_var.set(options[0])

        if prev_dst in code_to_option:
            self.target_var.set(code_to_option[prev_dst])
        elif "MDL" in code_to_option:
            self.target_var.set(code_to_option["MDL"])
        elif options:
            self.target_var.set(options[0])

    def _apply_rate_set_status(self, rate_set: RateSet) -> None:
        self._active_rates = rate_set
        self._populate_currencies(rate_set)
        date_str = rate_set.effective_date.strftime("%d.%m.%Y")
        if rate_set.origin == "earlier-date":
            req_str = rate_set.requested_date.strftime("%d.%m.%Y")
            self.status_label.configure(foreground="#b26a00")
            self.status_var.set(
                f"Earlier BNM rates used (effective {date_str}; no rates for {req_str})."
            )
        elif rate_set.origin == "cache":
            self.status_label.configure(foreground="#b26a00")
            self.status_var.set(
                f"Using cached rates from {rate_set.source} "
                f"(effective {date_str}; not current live rates)."
            )
        else:
            self.status_label.configure(foreground="#1b5e20")
            self.status_var.set(
                f"Rates loaded from {rate_set.source} (effective {date_str})."
            )

    def _prompt_use_cached_rates(self, cached: RateSet, reason_message: str) -> bool:
        date_str = cached.effective_date.strftime("%d.%m.%Y")
        prompt = (
            f"{reason_message}\n\n"
            f"Do you want to use the last cached rates from {cached.source} "
            f"(effective date: {date_str})?\n\n"
            "Note: Cached rates are not current live rates."
        )
        return messagebox.askyesno("Use Cached Rates?", prompt, parent=self.root)

    def _handle_load_outcome(self, outcome: RateLoadOutcome) -> None:
        self._set_busy(False)
        if outcome.status == "loaded" and outcome.rate_set is not None:
            self._apply_rate_set_status(outcome.rate_set)
            return

        if outcome.status == "cache_offer" and outcome.cached_rate_set is not None:
            if self._prompt_use_cached_rates(outcome.cached_rate_set, outcome.message):
                self._apply_rate_set_status(outcome.cached_rate_set)
            else:
                self._active_rates = None
                self.result_var.set("")
                self.meta_var.set("")
                self.status_label.configure(foreground="#b00020")
                self.status_var.set(
                    format_unavailable_message("Cached rates were declined.")
                )
            return

        self._active_rates = None
        self.result_var.set("")
        self.meta_var.set("")
        self.status_label.configure(foreground="#b00020")
        self.status_var.set(outcome.message or format_unavailable_message())

    def _handle_convert_outcome(self, outcome: ServiceOutcome) -> None:
        self._set_busy(False)
        if outcome.rate_set is not None and outcome.rate_set is not self._active_rates:
            self._apply_rate_set_status(outcome.rate_set)

        if outcome.status == "success" and outcome.result is not None:
            self._render_result(outcome.result)
            if outcome.result.origin == "earlier-date" and outcome.result.effective_date:
                self.status_label.configure(foreground="#b26a00")
                self.status_var.set(
                    f"Earlier BNM rate date used: "
                    f"{outcome.result.effective_date.strftime('%d.%m.%Y')}."
                )
            elif outcome.result.origin == "cache" and outcome.result.effective_date:
                self.status_label.configure(foreground="#b26a00")
                self.status_var.set(
                    f"Cached BNM rates used "
                    f"(effective {outcome.result.effective_date.strftime('%d.%m.%Y')}; "
                    "not current live rates)."
                )
            else:
                self.status_label.configure(foreground="#1b5e20")
                self.status_var.set("")
            return

        if outcome.status == "cache_offer" and outcome.cached_rate_set is not None:
            if self._prompt_use_cached_rates(outcome.cached_rate_set, outcome.message):
                self._apply_rate_set_status(outcome.cached_rate_set)
                raw_amount = self.amount_var.get()
                source_code = self._extract_code(self.source_var.get())
                target_code = self._extract_code(self.target_var.get())
                cached_outcome = self.service.convert(
                    raw_amount,
                    source_code,
                    target_code,
                    rate_set=outcome.cached_rate_set,
                )
                self._handle_convert_outcome(cached_outcome)
            else:
                self.result_var.set("")
                self.meta_var.set("")
                self.status_label.configure(foreground="#b00020")
                self.status_var.set(
                    format_unavailable_message("Cached rates were declined.")
                )
            return

        self.result_var.set("")
        self.meta_var.set("")
        self.status_label.configure(foreground="#b00020")
        self.status_var.set(outcome.message or format_unavailable_message())

    def _render_result(self, result: ConversionResult) -> None:
        self.result_var.set(
            f"{result.input_amount} {result.source_code} = {result.amount:.2f} {result.target_code}"
        )
        if result.effective_date is None or result.source is None:
            self.meta_var.set("Same currency selected; no exchange rate was needed.")
            return

        date_str = result.effective_date.strftime("%d.%m.%Y")
        if result.origin == "earlier-date":
            origin_note = "Earlier available rate date used"
        elif result.origin == "cache":
            origin_note = "Cached rates used (not current live rates)"
        else:
            origin_note = "Current BNM rate"

        self.meta_var.set(
            f"Source: {result.source} | Effective date: {date_str} ({origin_note})"
        )
