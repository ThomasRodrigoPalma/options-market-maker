import math
from statistics import NormalDist

def d_1(F, K, T, sigma):

    if T <= 0 or sigma <= 0 or F <= 0 or K<= 0:

        raise ValueError("Time to expiration, volatility, forward price, and strike price must be positive.")

    return (math.log(F / K) + 0.5 * sigma ** 2 * T) / (sigma * math.sqrt(T))

def black76(F, K, T, sigma, option_type):

    if T <= 0 or sigma <= 0 or F <= 0 or K <= 0:

        raise ValueError("Time to expiration, volatility, forward price, and strike price must be positive.")

    d1 = d_1(F, K, T, sigma)
    d2 = d1 - sigma * math.sqrt(T)

    if option_type == 'C':

        price = F * NormalDist().cdf(d1) - K * NormalDist().cdf(d2)

    elif option_type == 'P':

        price = K * NormalDist().cdf(-d2) - F * NormalDist().cdf(-d1)

    else:

        raise ValueError("Invalid option type. Use 'C' for call or 'P' for put.")

    return price

def vega(F, K, T, sigma):

    if T <= 0 or sigma <= 0 or F <= 0 or K <= 0:

        raise ValueError("Time to expiration, volatility, forward price, and strike price must be positive.")

    d1 = d_1(F, K, T, sigma)
    vega= F * NormalDist().pdf(d1) * math.sqrt(T)
    return vega

def delta(F, K, T, sigma, option_type):

    if T <= 0 or sigma <= 0 or F <= 0 or K <= 0:
    
        raise ValueError("Time to expiration, volatility, forward price, and strike price must be positive.")

    d1 = d_1(F, K, T, sigma)
    if option_type == 'C':
        delta = NormalDist().cdf(d1)
    elif option_type == 'P':
        delta = NormalDist().cdf(d1) - 1
    else:
        raise ValueError("Invalid option type. Use 'C' for Call and 'P' for Put.")
    return delta

def gamma(F, K, T, sigma):

    if T <= 0 or sigma <= 0 or F <= 0 or K <= 0:

        raise ValueError("Time to expiration, volatility, forward price, and strike price must be positive.")

    d1 = d_1(F, K, T, sigma)
    gamma = NormalDist().pdf(d1) / (F * sigma * math.sqrt(T))
    return gamma

def theta(F, K, T, sigma):

    if T <= 0 or sigma <= 0 or F <= 0 or K <= 0:
    
            raise ValueError("Time to expiration, volatility, forward price, and strike price must be positive.")

    d1 = d_1(F, K, T, sigma)
    theta_year = - (F * NormalDist().pdf(d1) * sigma) / (2 * math.sqrt(T))
    theta_daily = theta_year / 365
    return theta_daily

if __name__ == "__main__":

    test = black76(100, 100, 1, 0.2, 'C')
    test2 = black76(100, 100, 1, 0.2, 'P')

    print(f"Call Option Price: {test}")
    print(f"Put Option Price: {test2}")
    print(f"Vega: {vega(100, 100, 1, 0.6):.4f}")

    call_delta = delta(100, 100, 1, 0.2, 'C')
    put_delta = delta(100, 100, 1, 0.2, 'P')
    print(f"Call delta: {call_delta:.4f}")
    print(f"Put delta: {put_delta:.4f}")
    print(f"Call - put delta: {call_delta - put_delta:.4f}")

    for F in [50, 100, 200]:
        print(f"F={F}: call delta = {delta(F, 100, 1, 0.2, 'C'):.4f}")

    for F in [50, 100, 200]:
        print(f"F={F}: gamma = {gamma(F, 100, 1, 0.2):.6f}")

    for T in [1, 0.25, 0.02]:
        print(f"T={T}: theta per day = {theta(100, 100, T, 0.2):.6f}")