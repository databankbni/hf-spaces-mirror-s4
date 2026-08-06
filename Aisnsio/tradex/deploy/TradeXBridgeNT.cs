#region Using declarations
using System;
using System.Collections.Generic;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using NinjaTrader.Cbi;
using NinjaTrader.Core;
using NinjaTrader.Data;
using NinjaTrader.Gui;
using NinjaTrader.Gui.Tools;
using NinjaTrader.NinjaScript;
#endregion

// TradeXBridgeNT — places trades that TradeX publishes, on YOUR NinjaTrader account.
//
// Why an AddOn and not a Strategy: a Strategy trades the instrument of the chart
// it is attached to. A bridge has to place whatever instrument the plan names, on
// an account you choose, so it runs globally instead.
//
// This is also how a Tradovate or Rithmic account receives a trade. NinjaTrader
// connects to both as brokers, so the order is routed by NinjaTrader over your own
// connection. TradeX never holds a Tradovate or Rithmic credential — it only ever
// publishes a signal, and this AddOn decides whether to act on it.
//
// Install
//   1. In TradeX open EXECUTION BRIDGE, create a token for NinjaTrader, copy it.
//   2. NinjaTrader: New -> NinjaScript Editor -> right-click AddOns -> New AddOn.
//      Paste this file over the template and press F5 to compile.
//   3. Control Center -> New -> TradeX Bridge. Paste the token, pick the account,
//      leave "Allow trading" unticked until it shows Connected.
//
// Sizing: Quantity is fixed and set by you, because a futures contract is not
// divisible the way a forex lot is — there is no honest way to derive size from a
// risk percentage without knowing the tick value of every contract you might trade.
// Set it to what you are willing to lose if the stop is hit.

namespace NinjaTrader.NinjaScript.AddOns
{
    public class TradeXBridgeNT : NinjaTrader.NinjaScript.AddOnBase
    {
        private NTMenuItem menuItem;

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "TradeX Bridge";
                Description = "Places trade plans published by TradeX on your own account.";
            }
        }

        protected override void OnWindowCreated(Window window)
        {
            ControlCenterWindow cc = window as ControlCenterWindow;
            if (cc == null) return;

            System.Windows.Controls.Menu mainMenu = cc.FindFirst("ControlCenterMenuItemNew") as System.Windows.Controls.Menu;
            NTMenuItem newMenu = cc.FindFirst("ControlCenterMenuItemNew") as NTMenuItem;
            if (newMenu == null) return;

            menuItem = new NTMenuItem { Header = "TradeX Bridge" };
            menuItem.Click += (o, e) => new TradeXBridgeWindow().Show();
            newMenu.Items.Add(menuItem);
        }
    }

    public class TradeXBridgeWindow : NTWindow
    {
        private readonly TextBox tokenBox = new TextBox { Margin = new Thickness(6) };
        private readonly TextBox urlBox = new TextBox { Margin = new Thickness(6), Text = "https://ai.trade-x.co" };
        private readonly TextBox qtyBox = new TextBox { Margin = new Thickness(6), Text = "1" };
        private readonly ComboBox accountBox = new ComboBox { Margin = new Thickness(6) };
        private readonly CheckBox allowBox = new CheckBox { Content = "Allow trading", Margin = new Thickness(6) };
        private readonly TextBlock status = new TextBlock { Margin = new Thickness(6), TextWrapping = TextWrapping.Wrap };

        private Timer timer;
        private readonly object gate = new object();

        public TradeXBridgeWindow()
        {
            Caption = "TradeX Bridge";
            Width = 460; Height = 380;

            lock (Account.All)
                foreach (Account a in Account.All)
                    accountBox.Items.Add(a.Name);
            if (accountBox.Items.Count > 0) accountBox.SelectedIndex = 0;

            StackPanel p = new StackPanel { Margin = new Thickness(8) };
            p.Children.Add(new TextBlock { Text = "TradeX URL", Margin = new Thickness(6, 6, 6, 0) });
            p.Children.Add(urlBox);
            p.Children.Add(new TextBlock { Text = "Bridge token", Margin = new Thickness(6, 6, 6, 0) });
            p.Children.Add(tokenBox);
            p.Children.Add(new TextBlock { Text = "Account", Margin = new Thickness(6, 6, 6, 0) });
            p.Children.Add(accountBox);
            p.Children.Add(new TextBlock { Text = "Quantity per trade (contracts)", Margin = new Thickness(6, 6, 6, 0) });
            p.Children.Add(qtyBox);
            p.Children.Add(allowBox);

            Button start = new Button { Content = "Connect", Margin = new Thickness(6) };
            start.Click += (o, e) => Start();
            p.Children.Add(start);
            p.Children.Add(status);
            Content = p;

            Closed += (o, e) => { if (timer != null) timer.Dispose(); };
        }

        private void Start()
        {
            if (tokenBox.Text.Trim().Length < 20)
            {
                status.Text = "Paste the bridge token from TradeX first.";
                return;
            }
            if (timer != null) timer.Dispose();
            timer = new Timer(_ => Poll(), null, 0, 10000);
            status.Text = "Connected. Polling every 10 seconds.";
        }

        // Deliberately not re-entrant: a slow poll must not overlap the next one
        // and place the same trade twice.
        private void Poll()
        {
            if (!Monitor.TryEnter(gate)) return;
            try
            {
                string body = Http("GET", "/api/mt5bridge/pull", null);
                if (body == null) return;

                foreach (Match m in Regex.Matches(body, "\\{[^{}]*\\}"))
                {
                    string obj = m.Value;
                    string id = Str(obj, "id");
                    if (string.IsNullOrEmpty(id)) continue;
                    Handle(obj, id);
                }
            }
            catch (Exception ex)
            {
                Dispatch(() => status.Text = "Poll failed: " + ex.Message);
            }
            finally { Monitor.Exit(gate); }
        }

        private void Handle(string obj, string id)
        {
            string sym = Str(obj, "symbol");
            string side = Str(obj, "side");
            double entry = Num(obj, "entry");
            double stop = Num(obj, "stop_loss");
            double tp1 = Num(obj, "tp1");

            if (string.IsNullOrEmpty(sym) || entry <= 0 || stop <= 0)
            {
                Ack(id, false, "Incomplete signal — ignored.");
                return;
            }
            if (allowBox.Dispatcher.Invoke(() => allowBox.IsChecked != true))
            {
                Ack(id, false, "Allow trading is off in the bridge window — nothing was placed.");
                return;
            }

            Account acct = null;
            string wanted = accountBox.Dispatcher.Invoke(() => accountBox.SelectedItem as string);
            lock (Account.All)
                foreach (Account a in Account.All)
                    if (a.Name == wanted) { acct = a; break; }
            if (acct == null) { Ack(id, false, "No account selected."); return; }

            Instrument inst = Instrument.GetInstrument(sym);
            if (inst == null)
            {
                // Futures symbols differ per data provider; say so rather than
                // failing silently, because this is the usual first-run problem.
                Ack(id, false, "NinjaTrader does not know the instrument '" + sym +
                               "'. Check the symbol as your data provider names it.");
                return;
            }

            int qty;
            string qtyText = qtyBox.Dispatcher.Invoke(() => qtyBox.Text);
            if (!int.TryParse(qtyText, out qty) || qty <= 0)
            {
                Ack(id, false, "Quantity must be a positive whole number of contracts.");
                return;
            }

            try
            {
                OrderAction action = side == "buy" ? OrderAction.Buy : OrderAction.SellShort;
                Order parent = acct.CreateOrder(inst, action, OrderType.Market,
                    OrderEntry.Manual, TimeInForce.Day, qty, 0, 0, string.Empty,
                    "TradeX " + id.Substring(0, Math.Min(8, id.Length)), Core.Globals.MaxDate, null);
                acct.Submit(new[] { parent });

                // Stop and target as opposing stop/limit orders. A bridge trade
                // without its stop attached is the one failure mode that costs
                // real money, so it is submitted in the same breath as the entry.
                OrderAction exit = side == "buy" ? OrderAction.Sell : OrderAction.BuyToCover;
                Order stopOrder = acct.CreateOrder(inst, exit, OrderType.StopMarket,
                    OrderEntry.Manual, TimeInForce.Day, qty, 0, stop, string.Empty,
                    "TradeX-SL " + id.Substring(0, Math.Min(8, id.Length)), Core.Globals.MaxDate, null);
                acct.Submit(new[] { stopOrder });

                if (tp1 > 0)
                {
                    Order tpOrder = acct.CreateOrder(inst, exit, OrderType.Limit,
                        OrderEntry.Manual, TimeInForce.Day, qty, tp1, 0, string.Empty,
                        "TradeX-TP " + id.Substring(0, Math.Min(8, id.Length)), Core.Globals.MaxDate, null);
                    acct.Submit(new[] { tpOrder });
                }

                Ack(id, true, "Placed " + qty + " " + sym + " with stop" + (tp1 > 0 ? " and target." : "."));
                Dispatch(() => status.Text = "Placed " + side + " " + sym + " x" + qty);
            }
            catch (Exception ex)
            {
                Ack(id, false, "NinjaTrader refused the order: " + ex.Message);
            }
        }

        private void Ack(string id, bool placed, string note)
        {
            string account = accountBox.Dispatcher.Invoke(() => accountBox.SelectedItem as string) ?? "";
            string json = "{\"id\":\"" + id + "\",\"placed\":" + (placed ? "true" : "false") +
                          ",\"tickets\":[],\"note\":\"" + Escape(note) +
                          "\",\"account\":\"" + Escape(account) + "\"}";
            Http("POST", "/api/mt5bridge/ack", json);
        }

        private string Http(string method, string path, string body)
        {
            try
            {
                string baseUrl = urlBox.Dispatcher.Invoke(() => urlBox.Text.TrimEnd('/'));
                string token = tokenBox.Dispatcher.Invoke(() => tokenBox.Text.Trim());
                HttpWebRequest req = (HttpWebRequest)WebRequest.Create(baseUrl + path);
                req.Method = method;
                req.Timeout = 20000;
                req.Headers.Add("X-Bridge-Token", token);
                if (body != null)
                {
                    req.ContentType = "application/json";
                    byte[] data = Encoding.UTF8.GetBytes(body);
                    req.ContentLength = data.Length;
                    using (var st = req.GetRequestStream()) st.Write(data, 0, data.Length);
                }
                using (var resp = (HttpWebResponse)req.GetResponse())
                using (var rd = new System.IO.StreamReader(resp.GetResponseStream()))
                    return rd.ReadToEnd();
            }
            catch (WebException ex)
            {
                Dispatch(() => status.Text = "Request failed: " + ex.Message);
                return null;
            }
        }

        // The payload is ours and flat, so these two readers are enough and a
        // full JSON parser would be more code to get wrong.
        private static string Str(string src, string key)
        {
            Match m = Regex.Match(src, "\"" + key + "\"\\s*:\\s*\"([^\"]*)\"");
            return m.Success ? m.Groups[1].Value : "";
        }

        private static double Num(string src, string key)
        {
            Match m = Regex.Match(src, "\"" + key + "\"\\s*:\\s*(-?[0-9.eE+]+)");
            double v;
            return m.Success && double.TryParse(m.Groups[1].Value,
                System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out v) ? v : 0;
        }

        private static string Escape(string s)
        {
            return (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " ");
        }

        private void Dispatch(Action a)
        {
            try { status.Dispatcher.Invoke(a); } catch { }
        }
    }
}
