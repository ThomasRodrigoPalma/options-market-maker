import math
from statistics import NormalDist

def black76(F, K, T, sigma, option_type):

    if T <= 0 or sigma <= 0 or F <= 0 or K <= 0:

        raise ValueError("Time to expiration and volatility must be positive.")

    d1 = (math.log(F / K) + 0.5 * sigma ** 2 * T) / (sigma * math.sqrt(T))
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

    d1 = (math.log(F / K) + 0.5 * sigma ** 2 * T) / (sigma * math.sqrt(T))
    vega= F * NormalDist().pdf(d1) * math.sqrt(T)
    return vega

if __name__ == "__main__":

    test = black76(100, 100, 1, 0.2, 'C')
    test2 = black76(100, 100, 1, 0.2, 'P')

    print(f"Call Option Price: {test}")
    print(f"Put Option Price: {test2}")
    print(f"Vega: {vega(100, 100, 1, 0.6):.4f}")