import re
from pydantic import main
from models import CountryName , CurrencyCountryResponse, CurrencyResponse
import requests



CURRENCY_REGIONS = {
    # Asia
    'jpy': 'Asia', 'cny': 'Asia', 'cnh': 'Asia', 'inr': 'Asia', 'krw': 'Asia',
    'idr': 'Asia', 'myr': 'Asia', 'thb': 'Asia', 'sgd': 'Asia',
    'twd': 'Asia', 'php': 'Asia', 'vnd': 'Asia', 'bdt': 'Asia', 'pkr': 'Asia',
    'lkr': 'Asia', 'npr': 'Asia', 'mmk': 'Asia', 'khr': 'Asia', 'lak': 'Asia',
    'mnt': 'Asia', 'afn': 'Asia', 'uzs': 'Asia', 'kzt': 'Asia', 'kgs': 'Asia',
    'tjs': 'Asia', 'tmt': 'Asia', 'btn': 'Asia', 'mvr': 'Asia', 'bnd': 'Asia',
    'bnb': 'Asia', 'tmm': 'Asia', 'mop': 'Asia', 'kpw': 'Asia',

    # Middle East
    'aed': 'Middle East', 'sar': 'Middle East', 'qar': 'Middle East',
    'kwd': 'Middle East', 'bhd': 'Middle East', 'omr': 'Middle East',
    'jod': 'Middle East', 'ils': 'Middle East', 'iqd': 'Middle East',
    'irr': 'Middle East', 'lbp': 'Middle East', 'syp': 'Middle East',
    'yer': 'Middle East',

    # Europe
    'eur': 'Europe', 'gbp': 'Europe', 'chf': 'Europe', 'nok': 'Europe',
    'sek': 'Europe', 'dkk': 'Europe', 'pln': 'Europe', 'czk': 'Europe',
    'huf': 'Europe', 'ron': 'Europe', 'bgn': 'Europe', 'hrk': 'Europe',
    'rsd': 'Europe', 'isk': 'Europe', 'bam': 'Europe', 'mkd': 'Europe',
    'all': 'Europe', 'mdl': 'Europe', 'gel': 'Europe', 'azn': 'Europe',
    'azm': 'Europe', 'amd': 'Europe', 'byn': 'Europe', 'byr': 'Europe',
    'uah': 'Europe', 'rub': 'Europe', 'try': 'Europe', 'bef': 'Europe',
    'ats': 'Europe', 'fim': 'Europe', 'grd': 'Europe', 'hkd': 'Europe',
    'sit': 'Europe', 'skk': 'Europe', 'ltl': 'Europe', 'lvl': 'Europe',
    'eek': 'Europe', 'mtl': 'Europe', 'cyp': 'Europe', 'iep': 'Europe',
    'dem': 'Europe', 'nlg': 'Europe', 'frf': 'Europe', 'pte': 'Europe',
    'esp': 'Europe', 'itl': 'Europe', 'luf': 'Europe', 'val': 'Europe',
    'rol': 'Europe',

    # Americas
    'usd': 'Americas', 'cad': 'Americas', 'mxn': 'Americas', 'brl': 'Americas',
    'ars': 'Americas', 'clp': 'Americas', 'cop': 'Americas', 'pen': 'Americas',
    'uyu': 'Americas', 'pyg': 'Americas', 'bob': 'Americas', 'vef': 'Americas',
    'ves': 'Americas', 'gyd': 'Americas', 'srd': 'Americas', 'ttd': 'Americas',
    'jmd': 'Americas', 'dop': 'Americas', 'htg': 'Americas', 'cup': 'Americas',
    'cuc': 'Americas', 'bsd': 'Americas', 'bzd': 'Americas', 'gtq': 'Americas',
    'hnl': 'Americas', 'nio': 'Americas', 'crc': 'Americas', 'pab': 'Americas',
    'awg': 'Americas', 'ang': 'Americas', 'bbd': 'Americas', 'xcd': 'Americas',
    'kyd': 'Americas', 'cad': 'Americas', 'svc': 'Americas', 'ved': 'Americas',
    'veb': 'Americas',

    # Africa
    'zar': 'Africa', 'ngn': 'Africa', 'egp': 'Africa', 'kes': 'Africa',
    'ghc': 'Africa', 'ghs': 'Africa', 'tzs': 'Africa', 'ugx': 'Africa',
    'etb': 'Africa', 'mad': 'Africa', 'tnd': 'Africa', 'dzd': 'Africa',
    'lyd': 'Africa', 'sdg': 'Africa', 'aoa': 'Africa', 'xof': 'Africa',
    'xaf': 'Africa', 'mzn': 'Africa', 'zmw': 'Africa', 'bwp': 'Africa',
    'mur': 'Africa', 'scr': 'Africa', 'rwf': 'Africa', 'bif': 'Africa',
    'cdf': 'Africa', 'gmd': 'Africa', 'gnf': 'Africa', 'kmf': 'Africa',
    'lsl': 'Africa', 'mga': 'Africa', 'mwk': 'Africa', 'nad': 'Africa',
    'sos': 'Africa', 'stn': 'Africa', 'szl': 'Africa', 'cve': 'Africa',
    'djf': 'Africa', 'ern': 'Africa', 'sll': 'Africa', 'mru': 'Africa',
    'lrd': 'Africa', 'sdd': 'Africa', 'mzm': 'Africa', 'zmk': 'Africa',
    'stn': 'Africa', 'top': 'Africa', 'mgf': 'Africa', 'ghc': 'Africa',

    # Metals
    'xau': 'Metals', 'xag': 'Metals', 'xpt': 'Metals', 'xpd': 'Metals',
    'xaut': 'Metals', 'paxg': 'Metals',

    # Oceania (fix AUD/NZD showing as Other)
    'aud': 'Oceania', 'nzd': 'Oceania', 'fjd': 'Oceania', 'pgk': 'Oceania',
    'wst': 'Oceania', 'sbd': 'Oceania', 'vuv': 'Oceania', 'tvd': 'Oceania',
    'top': 'Oceania',

    # Crypto
    'btc': 'Crypto', 'eth': 'Crypto', 'usdt': 'Crypto', 'bnb': 'Crypto',
    'usdc': 'Crypto', 'xrp': 'Crypto', 'ada': 'Crypto', 'doge': 'Crypto',
    'sol': 'Crypto', 'trx': 'Crypto', 'dot': 'Crypto', 'matic': 'Crypto',
    'avax': 'Crypto', 'dai': 'Crypto', 'shib': 'Crypto', 'uni': 'Crypto',
    'link': 'Crypto', 'atom': 'Crypto', 'ltc': 'Crypto', 'bch': 'Crypto',
    'xlm': 'Crypto', 'algo': 'Crypto', 'xmr': 'Crypto', 'etc': 'Crypto',
    'fil': 'Crypto', 'vet': 'Crypto', 'icp': 'Crypto', 'xtz': 'Crypto',
    'aave': 'Crypto', 'grt': 'Crypto', 'eos': 'Crypto', 'cake': 'Crypto',
    'neo': 'Crypto', 'kcs': 'Crypto', 'waves': 'Crypto', 'comp': 'Crypto',
    'mkr': 'Crypto', 'snx': 'Crypto', 'crv': 'Crypto', 'bat': 'Crypto',
    'zec': 'Crypto', 'dash': 'Crypto', 'hot': 'Crypto', 'qtum': 'Crypto',
    'btt': 'Crypto', 'chz': 'Crypto', 'enj': 'Crypto', 'sand': 'Crypto',
    'mana': 'Crypto', 'axs': 'Crypto', 'theta': 'Crypto', 'ftm': 'Crypto',
    'hbar': 'Crypto', 'near': 'Crypto', 'flow': 'Crypto', 'arb': 'Crypto',
    'op': 'Crypto', 'apt': 'Crypto', 'sui': 'Crypto', 'pepe': 'Crypto',
    'busd': 'Crypto', 'tusd': 'Crypto', 'usdp': 'Crypto', '1inch': 'Crypto',
    'agix': 'Crypto', 'akt': 'Crypto', 'amp': 'Crypto', 'ape': 'Crypto',
    'ar': 'Crypto', 'bake': 'Crypto', 'bsv': 'Crypto', 'bsw': 'Crypto',
    'btg': 'Crypto', 'celo': 'Crypto', 'cfx': 'Crypto', 'cspr': 'Crypto',
    'cvx': 'Crypto', 'cro': 'Crypto', 'xec': 'Crypto', 'xem': 'Crypto',
    'egld': 'Crypto', 'eurc': 'Crypto', 'ldo': 'Crypto', 'leo': 'Crypto',
    'lrc': 'Crypto', 'luna': 'Crypto', 'lunc': 'Crypto', 'kas': 'Crypto',
    'kava': 'Crypto', 'mina': 'Crypto', 'nexo': 'Crypto', 'okb': 'Crypto',
    'one': 'Crypto', 'pol': 'Crypto', 'rpl': 'Crypto', 'rune': 'Crypto',
    'rvn': 'Crypto', 'stx': 'Crypto', 'xbt': 'Crypto', 'xch': 'Crypto',
    'xdc': 'Crypto', 'zil': 'Crypto', 'usdd': 'Crypto', 'gusd': 'Crypto',
    'frax': 'Crypto', 'fei': 'Crypto', 'inj': 'Crypto', 'imx': 'Crypto',
    'gno': 'Crypto', 'gmx': 'Crypto', 'gt': 'Crypto', 'ht': 'Crypto',
    'dfi': 'Crypto', 'dydx': 'Crypto', 'dcr': 'Crypto', 'ont': 'Crypto',
    'ton': 'Crypto', 'twt': 'Crypto', 'woo': 'Crypto', 'gala': 'Crypto',
    'flr': 'Crypto', 'ftt': 'Crypto', 'fet': 'Crypto', 'kda': 'Crypto',
    'klay': 'Crypto', 'knc': 'Crypto', 'ksm': 'Crypto', 'mbx': 'Crypto',
    'qnt': 'Crypto', 'spl': 'Crypto', 'wemix': 'Crypto', 'srg': 'Crypto',
    'nft': 'Crypto', 'ordi': 'Crypto', 'pi': 'Crypto',
}

# Fallback: auto-detect crypto by checking if it has no fiat characteristics
KNOWN_FIAT_CODES = {'usd', 'eur', 'gbp', 'jpy'}  # already in map above

def get_region(code: str) -> str:
    return CURRENCY_REGIONS.get(code.lower(), 'Other')


class CurrencyExchange:

    def get_all_currency(self) -> CurrencyCountryResponse:

        country_response = requests.get('https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies.json')
        currency_names = country_response.json()
        
        rates_response = requests.get('https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/pkr.json')
        pkr_rates = rates_response.json().get('pkr', {})
        
        # Only include currencies that exist in both datasets
        currency_list = []
        for currency_code in currency_names:
            if currency_code in pkr_rates:
                currency_list.append(
                    CurrencyResponse(
                        country=currency_names[currency_code],
                        currency= (1 / pkr_rates[currency_code]),
                        currencyName= currency_code.upper(),
                        type= get_region(currency_code)
                    )
                )
        
        return CurrencyCountryResponse(response=currency_list)


if __name__ == "__main__":
    currencyExchange = CurrencyExchange()

    response = currencyExchange.get_all_currency()
    print(response)

