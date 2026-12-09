# User Interface Contract

## Conversion Form

- Show an amount field, source-currency selector, target-currency selector, and Convert button.
- Keep Convert disabled while the amount is empty or either currency is unselected.
- Reject empty, non-numeric, non-finite, zero, and negative amounts with clear feedback and no
  conversion result.
- Allow the same source and target currency; return the entered amount rounded to two decimal
  places and indicate that no exchange rate was needed.

## Result

For a rate-based conversion, show the target amount to two decimal places, the BNM source, and
the effective date supplied by the rate set actually used. Mark a result as using an earlier
date or cached data when applicable; never describe cached data as current.

## Loading and Failure

- Keep the window responsive while the non-UI service performs network work.
- Render service outcomes on the Tkinter event loop; the GUI does not perform rate lookup,
  fallback selection, conversion arithmetic, or cache decisions itself.
- On timeout, network failure, invalid feed data, or exhausted date search, show a clear message
  and offer saved rates when available.
- If no usable live or cached rate set exists, identify BNM as the source, state that no usable
  rate or effective date is available, and do not display a rate-based result.
- If a valid requested date has no rates but an earlier date returns rates, identify that the
  earlier rate date was used.
