import asyncio
import bittensor as bt
import gradio as gr
import pandas as pd
import time

# primitive caching
g_cached_data: pd.DataFrame | None = None
g_last_fetch_time = 0.0


async def fetch_incentive_data() -> pd.DataFrame:
    data = []
    async with bt.Client(network="finney") as client:
        print("connected to subtensor")
        subnets = await client.subnets.all()
        print("fetched all subnets")
        metagraphs = await asyncio.gather(*[client.subnets.metagraph(subnet.netuid, commitments=False) for subnet in subnets])
        print("fetched all metagraphs")

    assert subnets, "WTF"
    assert metagraphs, "WTF"

    for metagraph in metagraphs:
        if metagraph is None or metagraph.netuid == 0:
            continue

        sn = metagraph.netuid

        # The incentives that are assigned to the owner hotkey are being burned/not given out
        #  by Maciej Kula [Bo𝞃, Bo𝞃] 23.07.2025
        addresses = [("hotkey", metagraph.owner_hotkey)] # So don't include ("coldkey", metagraph.owner_coldkey).

        for key_type, address in addresses:
            neuron = metagraph.by_hotkey(address)
            incentive = neuron.incentive if neuron else 0.0
            uid = neuron.uid if neuron else "-"

            data.append([
                f"[netuid: {sn} / {metagraph.name}](https://taostats.io/subnets/{sn})",
                round(metagraph.price or 0.0, 6),
                round(incentive*100, 2),
                f"[{address}](https://taostats.io/{key_type}/{address}) [{uid}]"
            ])
            break

    df = pd.DataFrame(data, columns=["Subnet", "α to τ", "Burn (%)", "Address [UID]"]) # type: ignore
    print(f"{len(data)} subnets, {sum(1 for row in data if row[2] > 0)} burn")
    return df


async def get_cached_data() -> tuple[str, pd.DataFrame]:
    global g_cached_data, g_last_fetch_time
    if g_cached_data is None or (time.time() - g_last_fetch_time) > 1200: # 20 min
        g_last_fetch_time = time.time()
        g_cached_data = await fetch_incentive_data()

    time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(g_last_fetch_time + 1200))
    return time_str, g_cached_data


with gr.Blocks(title="Bittensor Subnet Incentives") as demo:
    gr.HTML(
        """
        <div style="text-align: center">
            <h1>Burntensor</h1>
            <img src='https://huggingface.co/spaces/pawkanarek/burntensor/resolve/main/assets/burn.gif' widht=200 style="display: block; margin: 0 auto;" />
            <h3>This dashboard displays the burn percentage set by subnet owners for miners. Fetching data takes ~1min</h3>
        </div>
        """
    )
    next_process_text = gr.Textbox(label="Next refresh time", interactive=False)
    output_df = gr.DataFrame(
        datatype=["markdown", "number", "number", "markdown"],
        label="Subnet Burn Data",
        show_row_numbers=True,
        interactive=False,
        max_height=1000000
    )
    demo.load(get_cached_data, None, [next_process_text, output_df])
    demo.launch()
