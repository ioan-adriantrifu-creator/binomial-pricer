# Binomial option pricer

Prices European and American calls and puts on a binomial tree, following the binomial model in Shreve, *Stochastic Calculus for Finance I*. In live mode it compares its price with the market and computes the implied volatility with the same tree, for one option and across the strikes of its expiry.

## Findings

Two terms first. Historical volatility is estimated from past returns. Implied volatility is the value that makes a pricing model reproduce the market price of an option.

Run of 4 December 2026 on a Tesla call, strike 400, expiry 19 March 2027, spot 413.11, interest rate 4.31%:

| | volatility | price |
|---|---|---|
| Tree, volatility of the last 126 trading days | 0.546 | 56.12 |
| Market, bid and ask | | 49.50 and 50.55 |
| Tree, volatility fitted to the market mid | 0.473 | 50.03 |

The table is output of that run. The last price is the mid of bid and ask. Volatilities are annualised over 252 trading days.

1. Volatility decides the price. Run forward, with the volatility of the last 126 trading days, the pricer is 6.1 above the market mid. Run backward, the tree needs 0.473 to reproduce the mid, so the market expects less movement than the last six months showed. One point of volatility moves this price by 0.84. One tenth of a percentage point in the interest rate moves it by 0.06. Interpolating between the 3-month and 6-month Treasury rates, where I had spent most of my care, changed it by about one cent.

2. One volatility does not fit all strikes. Fitted strike by strike, the implied volatility falls from about 0.63 at strike 250 to about 0.48 at the spot price and to about 0.44 near strike 560. Beyond that it rises slightly, to about 0.45 at strike 660. Options that pay only after a large fall carry the highest volatility. A tree with one volatility can match one strike at a time and never the whole curve.

![Implied volatility across strikes, fitted with the tree, Tesla, expiry 19 March 2027](smile.png)

Implied volatility fitted with the tree at 63 strikes, from puts below the spot price and calls above it. The dotted line is the historical volatility. Where the curve switches from puts to calls, the two sides meet within one point. This is one run on one contract, so both findings are observations and have not been tested further.

## What it does

- Backward induction on a recombining tree, with early exercise for American options and the hedge ratio (delta) at the root.
- Fixed mode: one test case with constant rate and volatility.
- Live mode, for a US stock or index: spot price, dividends and option quotes from Yahoo Finance, Treasury rates from FRED interpolated to the option's maturity, trading days from the NYSE calendar, volatility estimated from past returns.
- Index options are priced as European and stock options as American, as their contracts specify.
- In live mode the model price is printed next to the market bid and ask. A bisection on the tree then finds the volatility that reproduces the market mid, and the hedge ratio at that volatility.
- The same bisection can be run across the strikes of the expiry and plotted. It takes puts below the spot price and calls above it, for strikes between 0.6 and 1.6 times the spot price that have a bid, with 200 steps per tree instead of 1000.

## Run

```
pip install numpy pandas matplotlib yfinance pandas_market_calendars
python Pricer.py
```

Needs Python 3.10 or newer. The script asks for the option type and the mode. In live mode it also asks for a ticker (`TSLA`, `^SPX`), a strike and an expiry date.

## Checks

- Shreve's examples (S0 = 4, u = 2, d = 1/2, r = 1/4, K = 5): one-period call 1.20, two-period European put 0.96, two-period American put 1.36. To reproduce them, call `tree` with N steps, sigma = ln 2 · √N and r = N · ln 1.25, which gives u = 2, d = 1/2 and a growth factor of 1.25 per step.
- S0 = K = 100, r = 5%, sigma = 0.4, T = 1, N = 1000 (the fixed mode): call 18.019, put 13.142. The Black-Scholes values are 18.023 and 13.146.
- The implied-volatility solver returns 0.400 when given those two prices, and also for the American put at 13.666. With the 200 steps used for the plot it returns 0.400 as well.

## AI Assistance

Claude reviewed that code, found the bugs in it and helped with the syntax for the live-input block, the comparison with market quotes. It also drafted this README.

## Limits

One constant volatility for all strikes, so the smile is not reproduced. Dividends enter as a continuous yield. No Black-Scholes or Monte Carlo pricer: the tree is the only method. The fitted volatility is only as sharp as the quotes behind it: the bid and ask of the 400 call correspond to 0.467 and 0.479. The spot price and the option quotes come from separate requests and need not be from the same moment. A difference of 1.35 in the spot price shifts the fitted volatility by one point.
