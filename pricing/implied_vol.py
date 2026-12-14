import math
from statistics import NormalDist
from black76 import black76, vega

def check_price_bounds(price, F, K, option_type):

    intrinsic_value_call = max(0, F-K)
    intrinsic_value_put = max(0, K-F)
    
    if option_type == 'C' and (price < intrinsic_value_call or price > F):
        raise ValueError("Price is out of bounds for a call option.")
    elif option_type == 'P' and (price < intrinsic_value_put or price > K):
        raise ValueError("Price is out of bounds for a put option.")

def implied_volatility_bisection(price, F, K, T, option_type, tolerance=1e-8, max_iterations=100):

    lower_bound = 0.0001
    upper_bound = 5.0
    check_price_bounds(price, F, K, option_type)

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

def implied_volatility_newton(price, F, K, T, option_type, tolerance=1e-8, max_iterations=100):

    lower_bound = 0.0001
    upper_bound = 5.0
    min_vega = 1e-8
    check_price_bounds(price, F, K, option_type)

    sigma = 0.5

    for i in range(max_iterations):

        model_price = black76(F, K, T, sigma, option_type)
        difference = model_price - price

        if abs(difference) <= tolerance:
            return sigma
        else:
            vega_value = vega(F, K, T, sigma)
            if vega_value <= min_vega:
                return implied_volatility_bisection(price, F, K, T, option_type, tolerance, max_iterations)
            sigma = sigma - (difference / vega_value)
            if sigma <= lower_bound or sigma > upper_bound:
                return implied_volatility_bisection(price, F, K, T, option_type, tolerance, max_iterations)

    return implied_volatility_bisection(price, F, K, T, option_type, tolerance, max_iterations)

if __name__ == "__main__":
    tests = [
        (100, 100, 1, 0.6, 'C'),
        (100, 100, 1, 0.6, 'P'),
        (100, 200, 0.05, 0.6, 'C'),
    ]
    for F, K, T, true_sigma, option_type in tests:
        price = black76(F, K, T, true_sigma, option_type)
        print(f"F={F} K={K} T={T} {option_type} price={price:.10f}")
        iv = implied_volatility_newton(price, F, K, T, option_type)
        print(f"  True: {true_sigma}  Newton: {iv:.10f}")
