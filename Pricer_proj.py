import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from urllib.error import URLError
import yfinance as yf
from datetime import date, datetime, timedelta
import pandas_market_calendars as mcal

#European and American option pricer (binomial tree)
# with a mode that takes the latest market data for any ticker.

#Mode
#baseline test case
r_fixed=0.05
s_fixed=0.4
S_0=100
K=100
T_cal=1
T_trade=1
q=0
american=False
etf={"^SPX":"SPY","^GSPC":"SPY","^NDX":"QQQ","^RUT":"IWM"}

#type
call = input("Is it a call option? ").strip().lower() in ("yes", "y", "true", "1")

#Index options (SPX, NDX, RUT) are European by contract, their dividend yield is read off the matching ETF
#Stock options are American, their dividend yield comes from the last year of payments

live = input("Live mode? 1 = live, 0 = default: ").strip().lower() in ("yes", "y", "true", "1")
if live: 
    print ("Provide stock or index ticker")
    ticker = input().strip().upper()
    stock=yf.Ticker(ticker)
    hist = stock.history(period="5y")
    if hist.empty: 
        raise SystemExit(f"no price data for {ticker}")
    S_0=hist["Close"].iloc[-1]

    if ticker.startswith("^"):
        american=False
        if ticker in etf:
            h=yf.Ticker(etf[ticker]).history(period="1y")
            q=h["Dividends"].sum()/h["Close"].iloc[-1]
        else:
            print("no dividend proxy for this index, using q=0")
    else:
        american=True
        q=hist["Dividends"].iloc[-252:].sum()/S_0
    print(f"S_0={S_0:.2f}, q={q:.4f}, {'American' if american else 'European'}")

    #Strike 
    K=float(input("Insert strike price "))

    #time
    expiry=datetime.strptime(input("Expiry date (DD.MM.YYYY): ").strip(),"%d.%m.%Y").date()
    today=date.today()
    T_cal=(expiry-today).days/365
    trade_days=mcal.get_calendar("NYSE").valid_days(start_date=today+timedelta(days=1),end_date=expiry)
    T_trade=len(trade_days)/252
    if T_trade<=0:
        raise SystemExit("expiry must be at least one trading day ahead")




def live_rate(T_cal):
    if not live: 
        return r_fixed
    rates={1/12:"DGS1MO",0.25:"DGS3MO",0.5:"DGS6MO",1:"DGS1",2:"DGS2",3:"DGS3",5:"DGS5"}
    mats=list(rates.keys())
    mats.append(T_cal)
    mats.sort()
    i=mats.index(T_cal)
    if i==0: 
        left=right=mats[1]
    elif i==len(mats)-1: 
        left=right=mats[i-1]
    else: 
        left,right=mats[i-1],mats[i+1]
    left_id=rates[left]
    right_id=rates[right]
    df=[]
    for sid in [left_id,right_id]:
        try: 
            df.append(pd.read_csv(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"))
        except (URLError, pd.errors.EmptyDataError, pd.errors.ParserError, IndexError) as e:
            print(e)
            return r_fixed 
    try:
        left_rate=df[0][left_id].dropna().iloc[-1]/100
        right_rate=df[1][right_id].dropna().iloc[-1]/100
    except (KeyError,IndexError) as e:
        print(f"{e}, using fixed rate")
        return r_fixed
    if not (0<=left_rate<0.25 and 0<=right_rate<0.25):
        print("implausible rate, using fixed rate")
        return r_fixed
    return np.interp(T_cal,[left,right],[2*np.log(1+left_rate/2),2*np.log(1+right_rate/2)])
    
r=live_rate(T_cal)

def volatility(T_trade):
    if not live: return s_fixed
    cl=hist["Close"].to_numpy()
    n=max(round(252*T_trade),126)
    log_returns=np.log(cl[1:]/cl[:-1])[-n:] #Hull recommendation
    daily=np.sqrt((log_returns@log_returns)/len(log_returns) )
    return np.sqrt(252)*daily

s=volatility(T_trade)


#Binomial tree
def tree(s,N=1000,K=K,call=call):
    u=np.exp(s*np.sqrt(T_trade/N))
    d=1/u

    def S_price(n,j): return S_0*(u**j)*(d**(n-j))

    def g(n,j):
        if call:
            return max(S_price(n,j)-K,0)
        else:
            return max(K-S_price(n,j),0)

    delta_t=T_cal/N
    R=np.exp(r*delta_t)
    p_tilde=(R*np.exp((-q)*delta_t)-d)/(u-d)
    q_tilde=1-p_tilde
    if not 0<p_tilde<1:
        raise SystemExit("no-arbitrage condition violated, increase N")

    option_tree=np.zeros((N+1,N+1))

    #initialize
    for i in range(0,N+1):
        option_tree[i][N]=g(N,i) #v_N(j)=g(S) condition

    #computation
    for j in range(N,0,-1):
        for i in range(1,j+1):
            value=(1/R)*( p_tilde*option_tree[i][j]+q_tilde*option_tree[i-1][j] )
            if american:
                option_tree[i-1][j-1]=max(g(j-1,i-1),value)
            else:
                option_tree[i-1][j-1]=value

    delta=(1/(S_0*(u-d)))*(option_tree[1][1]-option_tree[0][1])
    return option_tree[0][0],delta

price,delta=tree(s)
print(f"r={r:.4f}")
print(f"{'historical' if live else 'fixed'} sigma {s:.3f} -> price {price:.2f}, hedge {delta:.2f}")

#volatility to reproduce price (bisection)
def implied_vol(target,K=K,call=call,N=1000,lo=0.01,hi=3.0):
    if not tree(lo,N,K,call)[0]<target<tree(hi,N,K,call)[0]:
        return None
    while hi-lo>1e-4:
        m=(lo+hi)/2
        if tree(m,N,K,call)[0]>target: hi=m
        else: lo=m
    return (lo+hi)/2


chain=None
if live:
    try:
        chain=stock.option_chain(expiry.strftime("%Y-%m-%d"))
        tab=chain.calls if call else chain.puts
        row=tab[tab["strike"]==K].iloc[0]
    except (ValueError,IndexError):
        print("no market quote for this strike and expiry")
    else:
        bid,ask=row["bid"],row["ask"]
        print(f"market: bid {bid:.2f}, ask {ask:.2f}")
        s_fit=implied_vol((bid+ask)/2) if bid>0 else None
        if s_fit is None:
                print("no implied volatility for this quote")
        else:
                print(f"implied sigma {s_fit:.3f}, hedge {tree(s_fit)[1]:.2f}")
                
#smile
if chain is not None and input("Plot the smile?: ").strip().lower() in ("yes","y","1","yeah","yup","sure"):
    c,p=chain.calls.assign(is_call=True),chain.puts.assign(is_call=False)
    otm=pd.concat([p[p["strike"]<S_0],c[c["strike"]>=S_0]])
    otm=otm[(otm["bid"]>0)&(otm["ask"]>=otm["bid"])&otm["strike"].between(0.6*S_0,1.6*S_0)]
    print(f"fitting {len(otm)} strikes...")
    fit=[implied_vol((b+a)/2,k,cl,N=200) for b,a,k,cl in zip(otm["bid"],otm["ask"],otm["strike"],otm["is_call"])]
    plt.plot(otm["strike"],np.array(fit,dtype=float),".-",label="implied sigma (puts below spot, calls above)")
    plt.axvline(S_0,ls="--",c="gray",label="spot")
    plt.axhline(s,ls=":",c="k",label="historical sigma")
    plt.xlabel("strike"); plt.ylabel("volatility"); plt.title(f"{ticker} {expiry}")
    plt.legend(); plt.show()
