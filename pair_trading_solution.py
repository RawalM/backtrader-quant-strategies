import backtrader as bt
import pandas as pd
import numpy as np
import yfinance as yf
from statsmodels.regression.linear_model import OLS
from statsmodels.tools.tools import add_constant

def extra1(prices1, prices2):
    """
    Compute hedge ratio using linear regression
    :param prices1: stock 1 prices with length `lookback`
    :param prices2: stock 2 prices with length `lookback`
    :return: LS_const, hedge_ratio
    """
    prices1 = np.array(prices1)
    prices2 = np.array(prices2)

    if np.any(np.isnan(prices1)) or np.any(np.isnan(prices2)):
        raise ValueError("Input prices contain NaN values.")

    X = add_constant(prices2)
    model = OLS(prices1, X).fit()
    hedge_ratio = model.params[1]
    LS_const = model.params[0]     
    return LS_const, hedge_ratio

def extra2(price1, price2, hedge_ratio, constant):
    """
    Compute the spread.
    :param price1: stock 1 price
    :param price2: stock 2 price
    :param hedge_ratio: self-explained.
    :param constant: self-explained.
    :return: Spread
    """
    spread = price1 - (hedge_ratio * price2 + constant)
    return spread

def extra3(spread):
    """
    Compute Z-score.
    :param spread: a list of spreads
    :return: Z-score
    """
    mean = np.mean(spread)
    std = np.std(spread)
    zscore = (spread[-1] - mean) / std if std != 0 else 0
    return zscore

def extra4():
    """
    :return: the final value after running your cerebro.
    """
    cerebro = bt.Cerebro()
    
    stock1_ticker = 'PEP'
    stock2_ticker = 'KO'
    start_date = '2018-12-16'
    end_date = '2024-12-31'
    
    combined_data = download_data(stock1_ticker, stock2_ticker, start_date, end_date)

    # Create data feeds
    data1 = bt.feeds.PandasData(dataname=combined_data, datetime='Date', 
                                 open=f'{stock1_ticker}_open', high=f'{stock1_ticker}_high', 
                                 low=f'{stock1_ticker}_low', close=f'{stock1_ticker}_close', 
                                 volume=f'{stock1_ticker}_volume')
    
    data2 = bt.feeds.PandasData(dataname=combined_data, datetime='Date', 
                                 open=f'{stock2_ticker}_open', high=f'{stock2_ticker}_high', 
                                 low=f'{stock2_ticker}_low', close=f'{stock2_ticker}_close', 
                                 volume=f'{stock2_ticker}_volume')

    cerebro.adddata(data1)
    cerebro.adddata(data2)

    cerebro.addstrategy(PairTradingStrategy)

    cerebro.broker.setcash(1000000.0)
    cerebro.broker.setcommission(commission=0.001)

    cerebro.run()
    final_value = cerebro.broker.getvalue()
    return final_value

class PairTradingStrategy(bt.Strategy):
    params = dict(
        zscore_entry=2.0, 
        zscore_exit=0.1, 
        lookback=30  
    )

    def __init__(self):
        self.stock1 = self.datas[0].close
        self.stock2 = self.datas[1].close
        self.spread = []
        self.hedge_ratio = None
        self.LS_const = None

    def next(self):

        if len(self) < self.params.lookback:
            return

        self.LS_const, self.hedge_ratio = extra1(prices1=self.stock1.get(size=self.params.lookback),prices2=self.stock2.get(size=self.params.lookback))
        spread_value = extra2(self.stock1[0], self.stock2[0], self.hedge_ratio, self.LS_const)
        self.spread.append(spread_value)

        if len(self.spread) < self.params.lookback:
            return
        if len(self.spread) > self.params.lookback:
            self.spread.pop(0)
        zscore = extra3(self.spread)
        if zscore > self.params.zscore_entry and not self.position:
            size_stock1 = 100
            size_stock2 = self.hedge_ratio * size_stock1
            self.sell(data=self.datas[0], size=size_stock1) 
            self.buy(data=self.datas[1], size=size_stock2)    

        elif zscore < -self.params.zscore_entry and not self.position:
            size_stock1 = 100
            size_stock2 = self.hedge_ratio * size_stock1
            self.buy(data=self.datas[0], size=size_stock1)   
            self.sell(data=self.datas[1], size=size_stock2)  

        elif abs(zscore) < self.params.zscore_exit and self.position:
            self.close(data=self.datas[0]) 
            self.close(data=self.datas[1]) 

def download_data(stock1_ticker, stock2_ticker, start_date, end_date):
    stock1_data = yf.download(stock1_ticker, start=start_date, end=end_date, auto_adjust=True)
    stock2_data = yf.download(stock2_ticker, start=start_date, end=end_date, auto_adjust=True)
    stock1_data = stock1_data.dropna()
    stock2_data = stock2_data.dropna()
    combined_data = pd.concat([stock1_data, stock2_data], axis=1, keys=[stock1_ticker, stock2_ticker])
    combined_data.columns = [f"{col[0].lower()}_{col[1].lower()}" for col in combined_data.columns]
    combined_data = combined_data.dropna()
    combined_data.reset_index(inplace=True)
    return combined_data

def main():
    stock1_ticker = 'PEP'
    stock2_ticker = 'KO'
    start_date = '2018-12-16'
    end_date = '2024-12-31'
    lookback = 30

    combined_data = download_data(stock1_ticker, stock2_ticker, start_date, end_date)


    prices1_sample = combined_data[f'{stock1_ticker.lower()}_close'].tail(lookback).tolist()
    prices2_sample = combined_data[f'{stock2_ticker.lower()}_close'].tail(lookback).tolist()
    latest_price1 = combined_data[f'{stock1_ticker.lower()}_close'].iloc[-1]
    latest_price2 = combined_data[f'{stock2_ticker.lower()}_close'].iloc[-1]


    try:
        ls_const_output, hedge_ratio_output = extra1(prices1_sample, prices2_sample)
        print(f"Output of extra1 (LS_const, Hedge Ratio): ({ls_const_output:.4f}, {hedge_ratio_output:.4f})")
    except ValueError as e:
        return


    if 'hedge_ratio_output' in locals() and 'ls_const_output' in locals():
        spread_output = extra2(latest_price1, latest_price2, hedge_ratio_output, ls_const_output)
        print(f"Output of extra2 (Spread): {spread_output:.4f}")

        spread_history = combined_data[f'{stock1_ticker.lower()}_close'].tail(lookback).values - (
            hedge_ratio_output * combined_data[f'{stock2_ticker.lower()}_close'].tail(lookback).values + ls_const_output
        )
        zscore_output = extra3(spread_history.tolist())
        print(f"Output of extra3 (Z-score): {zscore_output:.4f}")
    else:
        print("Could not calculate outputs of extra2 and extra3 due to errors in extra1.")

    print("\nBacktesting the Pair Trading Strategy:")
    print("Starting Portfolio Value: 1000000.00")
    final_value = extra4()
    print("Final Portfolio Value: %.2f" % final_value)

if __name__ == "__main__":
    main()
