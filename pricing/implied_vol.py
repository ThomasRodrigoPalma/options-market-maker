import math
from statistics import NormalDist
from black76 import black76

def implied_volatility_bisection(price, F, K, T, option_type, tolerance=1e-8, max_iterations=100):

    lower_bound = 0.0001
    upper_bound = 5.0
    intrinsic_value_call = max(0, F-K)
    intrinsic_value_put = max(0, K-F)

    if option_type == 'C' and (price < intrinsic_value_call or price > F):
        raise ValueError("Price is out of bounds for a call option.")
    elif option_type == 'P' and (price < intrinsic_value_put or price > K):
        raise ValueError("Price is out of bounds for a put option.")



    for i in range(max_iterations):

        mid_volatility = (lower_bound + upper_bound) / 2
        mid_price = black76(F, K, T, mid_volatility, option_type)
        difference = mid_price - price

        if abs(difference) <= tolerance:
            return mid_volatility
        elif difference > 0:
            upper_bound = mid_volatility
        else:
            lower_bound = mid_volatility      

    raise ValueError("Implied volatility not found within the specified bounds.")

if __name__ == "__main__":

    try:
        true_sigma = 0.6
        call_price = black76(100, 100, 1, true_sigma, 'C')
        put_price = black76(100, 100, 1, true_sigma, 'P')
        call_iv = implied_volatility_bisection(call_price, 100, 100, 1, 'C')
        put_iv = implied_volatility_bisection(put_price, 100, 100, 1, 'P')
        print(f"True Call IV: {true_sigma}, Calculated Call IV: {call_iv}")
        print(f"True Put IV: {true_sigma}, Calculated Put IV: {put_iv}")

    except ValueError as e:
        print(f"Error: {e}")
