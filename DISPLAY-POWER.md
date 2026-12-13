# Hardware display power (v0.1.1)

Display off and Bedtime now send DDC/CI VCP 0xD6 value 2 (standby); Display on sends value 1 (on). No Windows-wide standby message or simulated mouse movement is sent. Tested on Acer Nitro VG270 P6 over HDMI. Other monitors may not support wake in standby; use the physical power button if needed. Normal Windows idle, sleep and lock policies still apply.

Power targets physical DDC/CI monitor index 0 by default. On multi-monitor systems set `NOIR_POWER_MONITOR` to the intended physical enumeration index. If `NOIR_MONITOR` is a serial/name rather than a numeric index, set `NOIR_POWER_MONITOR` explicitly. Verify the target before using standby. The portable Windows build still requires live testing.
