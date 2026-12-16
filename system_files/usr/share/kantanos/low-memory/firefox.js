// KantanOS: Firefox on PCs with 12 GB of memory or less (/usr/libexec/kantanos/low-memory copies
// this into Firefox's system settings folder at start-up; PCs with more memory don't get it).
// These are only starting values: anything changed in about:config or Settings wins.

// Unload tabs you haven't looked at in a while when memory runs low, instead of the whole of
// Firefox being closed. They come back (reloaded) as soon as you click them. On Linux Firefox
// leaves this off unless it's switched on.
pref("browser.tabs.unloadOnLowMemory", true);
// "Low" = under 15% of the memory free, or under 1 GB (Firefox's own defaults are 5% / 200 MB,
// too late on an 8 GB PC: the system has started squeezing everything by then)
pref("browser.low_commit_space_threshold_percent", 15);
pref("browser.low_commit_space_threshold_mb", 1024);
// Fewer helper processes for web pages (8 by default; each one costs memory even when idle).
// Sites stay separated from each other for safety: that part is unchanged.
pref("dom.ipc.processCount", 4);
// After a restart, tabs from last time load only when you click them (Firefox's default; kept
// here so it stays that way)
pref("browser.sessionstore.restore_on_demand", true);
