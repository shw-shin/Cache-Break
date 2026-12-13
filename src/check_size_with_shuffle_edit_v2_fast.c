#define _GNU_SOURCE	/* [v2-E7] for sched_getcpu() and getloadavg() on Linux */
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <limits.h>
#include <stdint.h>
#include <time.h>
#include <sys/time.h>
#include <sys/types.h>
/* [v2-E7] extra headers for saving the CSV file and system information */
#include <stdarg.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#ifdef __linux__
#include <sched.h>
#endif
#ifdef __APPLE__
#include <sys/sysctl.h>
#endif

#define TICKS_PER_SECOND 1000000.0	/* One million ticks per second i.e. 1 usec per tick */

/*** Key changes:
 1. Changed calculation of bytes per int to bytes per pointer.  Corrects
    cache calculations where the size of a pointer != size of an int.
 2. Added option (FISHER_YATES_SHUFFLE) to scramble cache accesses.  Without this
    option, cache accesses are sequential.
 3. Changed output heading to read "Size (bytes)    Runtime (seconds)"
***/

/*** v2 changes (ELEC554 Cache Break, memory-mountain version)
 Base file : Canvas-Ref/check_size_with_shuffle_edit.c (left unchanged)
 Goal      : measure temporal locality (size axis) AND spatial locality
             (stride axis), i.e. the "memory mountain" of CSAPP 3e Sec. 6.6.1.
 Rule      : keep the original structure and the pointer-chasing core
             (next = *next). Every edited spot is tagged [v2-Ex] in the code.
 Target    : Linux / Unix (Intel i7-13700H via WSL2, Raspberry Pi 5,
             CLEAR Xeon server, Apple M1).
 Compile   : gcc -O2 -o check_v2_fast check_size_with_shuffle_edit_v2_fast.c -lm
             (use the same flags on every platform)
 FILE      : *** FAST variant *** = check_size_with_shuffle_edit_v2.c + [v2-E8].
             Identical except that large sizes use fewer timing trials
             (adjustable). The full-accuracy version is the _v2.c file.

 [v2-E0] Fix: timed loop removed by the optimizer (bug in the original).
         WHERE: global 'int ** volatile sink_next' (above main);
                'sink_next = next;' right after the warm-up loop and right
                after each timed trial (after the stop timer, not timed).
         HOW  : the original guard 'if (next == does_not_equal_next)' at the
                end of main() does not work with -O2: the compiler can prove
                the heap list never holds &setup_int_ptr, so it deletes the
                check AND every pointer-chasing loop (all times printed
                0.00000000). With -O0 the loops survive (in a test on the
                i7-13700H, -O0 and fixed -O2 gave the same times). A store to a
                volatile cannot be removed, so the loops must run at -O2.
                The original guard is left in place (harmless).

 [v2-E1] Stride sweep.
         WHERE: new variables strides[]/num_strides/s (after 'stride');
                a 'for (s ...)' loop opened right after the two malloc()s
                and closed right after the fprintf() of each result.
         HOW  : the array is allocated once per size; for each stride the
                original linking/shuffling code re-links the same array.
                strides[] = {1} reproduces the original program.
 [v2-E2] Number of accesses scales with the array + warm-up pass.
         WHERE: new variables 'laps' (play-with section) and 'iters';
                iters computed and a warm-up loop added just before the
                timing trials; the timed loop bound 'iterations' -> 'iters'.
         HOW  : iters = max(iterations, laps * num_array_indices), laps = 2.
                The original fixed 1M accesses never finished one lap on
                large arrays (e.g. sequential, >8MB at stride 1), so the
                real working set was smaller than the printed size.
                The warm-up walks one full lap before timing (as CSAPP
                run() does) so that every trial starts from a warm cache.
 [v2-E3] CSV output.
         WHERE: the first printf (now starts with '#'), the two header
                printf()s (replaced by one CSV header), and the result
                fprintf() (now one CSV row per size/stride).
         HOW  : columns = size_bytes,runtime_s (original two columns, same
                meaning) + shuffle,stride_elems,stride_bytes,nodes,iters,
                ns_per_access. Redirect to a file:  ./check_v2 > result.csv
 [v2-E4] Mode from the command line.
         WHERE: 'int main(void)' -> 'int main(int argc, char **argv)';
                an argv[1] check right after bytes_per_pointer_to_int is set.
         HOW  : ./check_v2 0 (sequential) | ./check_v2 1 (shuffle).
                No argument = the default FISHER_YATES_SHUFFLE value (1),
                i.e. the original behavior. Invalid values print usage.
                The mode is also written as a '# mode:' line in the output.
 [v2-E5] Portable random numbers.
         WHERE: xorshift64() + rng_state (above main); optional seed in
                argv[2] (next to the E4 check); the rand() call in the shuffle.
         HOW  : rand() -> xorshift64(). Same seed = same shuffle on every
                platform (fair comparison); 64-bit range instead of
                RAND_MAX (32767 on Windows). Seed is printed as '# seed:'.
 [v2-E5b] Two shuffle algorithms.
         WHERE: the 'random_i_index = ...' line in the shuffle loop; the
                allowed mode range in the E4 check (0..1 -> 0..2).
         HOW  : mode 1 = original rand()%m_index  -> Sattolo's algorithm
                         (i in 0..m-1; the original comment says Fisher-Yates
                         but the code is Sattolo).
                mode 2 = %(m_index+1)              -> true Fisher-Yates
                         (i in 0..m).
                Both give one cycle through all nodes, so results should
                match; comparing them checks that the measurement does not
                depend on the shuffle algorithm.
 [v2-E6] Repeat the whole sweep 3 times.
         WHERE: new variable 'repeats' (play-with section); a
                'for (run ...)' loop around the original 'while (size ...)'
                loop, with 'size' reset to its start value for every run;
                new CSV column 'run'.
         HOW  : each run is a complete size x stride sweep, so the runs are
                separated in time (catches background noise, frequency
                changes). Use mean +- std over runs to decide whether a
                difference between platforms is real. The random sequence
                continues across runs, so each run uses a different shuffle;
                the whole file is still reproducible from the seed.
 [v2-E7] Automatic CSV file + system information.
         WHERE: helper functions out(), current_cpu(), write_sysinfo() etc.
                (above main); file creation after the argument checks; all
                '#' lines and result rows now go through out(); new CSV
                column 'cpu'; a summary block before 'return 0'.
         HOW  : everything printed on the terminal is ALSO written to
                  results/<label>_m<mode>_<YYYYmmdd_HHMMSS>.csv
                label = 3rd argument, or the host name if not given.
                The file is flushed after every row, so a stopped run keeps
                its data. '#' lines record: date/time, host, OS, CPU model,
                compiler, page size, CPU count, cache sizes and line size
                (from the OS), load average, CPU frequency/governor (Linux),
                the core the program runs on, all settings, and at the end
                the total time. 'cpu' column = core used for that row
                (Linux; -1 elsewhere) -> shows if the OS moved the program.
 [v2-E8] (FAST variant only) Fewer trials for large sizes, adjustable.
         WHERE: new variable 'large_trials' (play-with section, default 3);
                optional 4th argument; 'trials_now' chosen just before the
                timing loop, whose bound 'number_of_trials' -> 'trials_now';
                new CSV column 'trials'; '_t<large_trials>' in the file name.
         HOW  : a size/stride point is "large" when iters > iterations,
                i.e. 2 x nodes > 1,000,000 (array/stride > 4 MB with 8-byte
                pointers). Such a trial already makes millions of accesses,
                so it averages itself; we only need a few trials to take
                the minimum and reject outliers. Small points keep
                number_of_trials (10), where one trial is only ~1 ms.
                large_trials = 10 -> same as the _v2.c file
                large_trials = 3  -> about 3x faster (default)
                large_trials = 1  -> fastest, no outlier rejection
                (one test showed a 442 ns outlier vs ~118 ns with 1 trial)
 Usage     : ./check_v2_fast [mode 0|1|2] [seed, 0 = default] [label] [large_trials]
             e.g. ./check_v2_fast 1 0 i7 3  ->  results/i7_m1_t3_<time>.csv
***/

/* [v2-E0] Every write to a volatile must really happen, so the loop that
   computes 'next' must really run, even with -O2. */
int ** volatile sink_next;

/* [v2-E5] Portable random numbers (xorshift64, Marsaglia 2003) replacing rand().
   rand() differs per C library (RAND_MAX is only 32767 on Windows, so large
   arrays were badly shuffled) and was never seeded. xorshift64 gives the SAME
   sequence on every platform for the same seed, and 64-bit range. */
static uint64_t rng_state = 88172645463325252ULL;	/* default seed (nonzero) */

static uint64_t xorshift64(void)
{
	rng_state ^= rng_state << 13;
	rng_state ^= rng_state >> 7;
	rng_state ^= rng_state << 17;
	return rng_state;
}

/* ------------------------------------------------------------------------
   [v2-E7] Helpers for the CSV file and the system information.
   ------------------------------------------------------------------------ */
static FILE *csv_fp = NULL;	/* the results/....csv file (NULL = terminal only) */

/* out(): printf to the terminal AND to the CSV file. */
static void out(const char *fmt, ...)
{
	va_list ap;
	va_start(ap, fmt);
	vfprintf(stdout, fmt, ap);
	va_end(ap);
	if (csv_fp)
	{
		va_start(ap, fmt);
		vfprintf(csv_fp, fmt, ap);
		va_end(ap);
	}
}

/* current_cpu(): the core this program is running on now (Linux only). */
static int current_cpu(void)
{
#ifdef __linux__
	return sched_getcpu();
#else
	return -1;
#endif
}

/* now_string(): local date/time as text, e.g. fmt = "%Y-%m-%d %H:%M:%S". */
static void now_string(char *buf, size_t n, const char *fmt)
{
	time_t t = time(NULL);
	strftime(buf, n, fmt, localtime(&t));
}

/* read_line(): first line of a text file (e.g. /sys/...), without '\n'. */
static int read_line(const char *path, char *buf, size_t n)
{
	FILE *f = fopen(path, "r");
	if (!f)
		return 0;
	if (!fgets(buf, (int)n, f))
	{
		fclose(f);
		return 0;
	}
	fclose(f);
	buf[strcspn(buf, "\n")] = 0;
	return 1;
}

/* print_loadavg(): 1/5/15-minute load (useful on the shared CLEAR server). */
static void print_loadavg(const char *when)
{
	double la[3];
	if (getloadavg(la, 3) == 3)
		out("# loadavg_%s: %.2f %.2f %.2f\n", when, la[0], la[1], la[2]);
}

#ifdef __linux__
/* cpuinfo_field(): value of the first "key : value" line in /proc/cpuinfo. */
static int cpuinfo_field(const char *key, char *buf, size_t n)
{
	char line[512];
	size_t klen = strlen(key);
	FILE *f = fopen("/proc/cpuinfo", "r");
	if (!f)
		return 0;
	while (fgets(line, sizeof line, f))
	{
		char *p;
		if (strncmp(line, key, klen) != 0 || (line[klen] != ' ' && line[klen] != '\t' && line[klen] != ':'))
			continue;
		p = strchr(line, ':');
		if (!p)
			continue;
		p++;
		while (*p == ' ')
			p++;
		p[strcspn(p, "\n")] = 0;
		snprintf(buf, n, "%s", p);
		fclose(f);
		return 1;
	}
	fclose(f);
	return 0;
}
#endif

#ifdef __APPLE__
/* sysctl helpers for macOS (Apple M1). */
static void print_sysctl_num(const char *name)
{
	unsigned char raw[8] = {0};
	size_t len = sizeof raw;
	if (sysctlbyname(name, raw, &len, NULL, 0) == 0)
	{
		long long v;
		if (len == sizeof(int32_t)) { int32_t t; memcpy(&t, raw, sizeof t); v = t; }
		else { int64_t t; memcpy(&t, raw, sizeof t); v = t; }
		out("# %s: %lld\n", name, v);
	}
}
static void print_sysctl_str(const char *name)
{
	char buf[256];
	size_t len = sizeof buf;
	if (sysctlbyname(name, buf, &len, NULL, 0) == 0)
		out("# %s: %s\n", name, buf);
}
#endif

/* write_sysinfo(): '#' lines describing the machine. */
static void write_sysinfo(void)
{
	char buf[256], path[256];
	struct utsname u;
	int c = current_cpu();

	now_string(buf, sizeof buf, "%Y-%m-%d %H:%M:%S %Z");
	out("# date_start: %s\n", buf);
	if (gethostname(buf, sizeof buf) == 0)
	{
		buf[sizeof buf - 1] = 0;
		out("# host: %s\n", buf);
	}
	if (uname(&u) == 0)
		out("# os: %s %s %s\n", u.sysname, u.release, u.machine);
#if defined(__VERSION__)
	out("# compiler: %s\n", __VERSION__);
#endif
#if defined(__OPTIMIZE__)
	out("# optimized_build: yes (-O1 or higher)\n");
#else
	out("# optimized_build: NO (-O0)  <-- compile with -O2 for comparable results\n");
#endif
	out("# pointer_bytes: %d\n", (int)sizeof(int *));
	out("# page_size: %ld\n", sysconf(_SC_PAGESIZE));
	out("# cpus_online: %ld\n", sysconf(_SC_NPROCESSORS_ONLN));

#ifdef __linux__
	/* CPU model: x86 has "model name"; Raspberry Pi has "Model" + "CPU part" */
	if (cpuinfo_field("model name", buf, sizeof buf))
		out("# cpu_model: %s\n", buf);
	if (cpuinfo_field("Model", buf, sizeof buf))
		out("# board_model: %s\n", buf);
	if (cpuinfo_field("CPU part", buf, sizeof buf))
		out("# cpu_part: %s\n", buf);
	/* Cache levels of the core we run on, as reported by the kernel */
	{
		int idx;
		int core = (c >= 0) ? c : 0;
		for (idx = 0; idx < 8; idx++)
		{
			char level[32], type[32], csize[32], line[32];
			snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cache/index%d/level", core, idx);
			if (!read_line(path, level, sizeof level))
				break;
			snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cache/index%d/type", core, idx);
			if (!read_line(path, type, sizeof type)) strcpy(type, "?");
			snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cache/index%d/size", core, idx);
			if (!read_line(path, csize, sizeof csize)) strcpy(csize, "?");
			snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cache/index%d/coherency_line_size", core, idx);
			if (!read_line(path, line, sizeof line)) strcpy(line, "?");
			out("# cache: L%s %s size=%s line=%sB\n", level, type, csize, line);
		}
		/* CPU frequency and governor (not available inside WSL) */
		snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq", core);
		if (read_line(path, buf, sizeof buf))
			out("# cpu_freq_cur_khz: %s\n", buf);
		snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cpufreq/cpuinfo_max_freq", core);
		if (read_line(path, buf, sizeof buf))
			out("# cpu_freq_max_khz: %s\n", buf);
		snprintf(path, sizeof path, "/sys/devices/system/cpu/cpu%d/cpufreq/scaling_governor", core);
		if (read_line(path, buf, sizeof buf))
			out("# cpu_governor: %s\n", buf);
	}
#endif
#ifdef __APPLE__
	print_sysctl_str("machdep.cpu.brand_string");
	print_sysctl_num("hw.cachelinesize");
	print_sysctl_num("hw.l1dcachesize");
	print_sysctl_num("hw.l2cachesize");
	print_sysctl_num("hw.l3cachesize");
	print_sysctl_num("hw.perflevel0.l1dcachesize");	/* P-cores */
	print_sysctl_num("hw.perflevel0.l2cachesize");
	print_sysctl_num("hw.perflevel1.l1dcachesize");	/* E-cores */
	print_sysctl_num("hw.perflevel1.l2cachesize");
#endif
	out("# cpu_at_start: %d\n", c);
	print_loadavg("start");
}

/* [v2-E4] was: int main(void)  (the argc/argv version was already here as a comment) */
int main(int argc, char **argv)
{
	/*** This is the start of the variables you can play with... ***/
    int size = 1024;			/* The minimum cache size tested for. */
	int maxSize = pow(2, 25);	/* maximum cache size tested for is 256 MB = 8 bytes per pointer * 2^25 ints */
    int number_of_trials = 10;	/* How many trials to run to look for the minimum time. */
    int iterations = 1000000;	/* perform one million accesses per test */
	int laps = 2;			/* [v2-E2] minimum full laps around the list per trial (K) */
	int repeats = 3;		/* [v2-E6] how many times the whole size x stride sweep is repeated */
	int large_trials = 3;		/* [v2-E8] trials for large points (iters > iterations); 4th argument overrides */
	int trials_now;			/* [v2-E8] trials used for the current point */
	int FISHER_YATES_SHUFFLE = 1;   /* 0 = no shuffle, 1 = shuffle */
	/*** ... and this is the end of the variable you can play with. ***/

	int min_size = size;	/* [v2-E6] 'size' is doubled in the loop; remember where each run starts */
	int run;		/* [v2-E6] current run, 1..repeats */
	char label[128], fname[300], tbuf[64];	/* [v2-E7] CSV file name parts */
	struct timeval prog_start, prog_end;	/* [v2-E7] total running time */

    int i, j, k, **next;
    struct timeval timer_start, timer_end;
    double start, finish, time, lowest_time;
    int setup_int, *setup_int_ptr, **does_not_equal_next;
	int bytes_per_pointer_to_int;
    int stride = 1; /* The stride is basically how much space we skip between
					 elements in the array.  If we increase the stride, we would
					 reduce the amount of spatial reuse. */
	/* [v2-E1] Stride sweep (in pointer-sized elements) for the memory mountain.
	   1..16 covers 64B lines (stride 8) and 128B lines (stride 16, e.g. Apple M1);
	   24 and 32 show the flat region beyond one access per line.
	   Setting this to {1} reproduces the original program. */
	int strides[] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 24, 32};
	int num_strides = sizeof(strides) / sizeof(strides[0]);
	int s;
	int iters;	/* [v2-E2] accesses actually timed per trial */
	
	/* In accessing the cache we will be storing pointers to ints.  So, we need
	   to know the number of bytes per pointer to an int... */
	bytes_per_pointer_to_int = sizeof(int *);

	/* [v2-E4] Optional first argument overrides FISHER_YATES_SHUFFLE, so the
	   same binary runs every mode without recompiling:
	     ./check_v2      -> default above (1 = shuffle, same as the original)
	     ./check_v2 0    -> sequential
	     ./check_v2 1    -> shuffle, original algorithm (Sattolo)
	     ./check_v2 2    -> shuffle, true Fisher-Yates          [v2-E5b]
	     ./check_v2 1 7  -> optional 2nd argument = random seed [v2-E5]
	     ./check_v2 1 0 i7 -> optional 3rd argument = label for the file name [v2-E7]
	                          (seed 0 = default seed)
	     ./check_v2_fast 1 0 i7 1 -> optional 4th argument = large_trials [v2-E8] */
	if (argc > 1)
	{
		FISHER_YATES_SHUFFLE = atoi(argv[1]);
		if (FISHER_YATES_SHUFFLE < 0 || FISHER_YATES_SHUFFLE > 2)	/* [v2-E5b] was: > 1 */
		{
			fprintf(stderr, "usage: %s [0|1|2] [seed] [label] [large_trials]   (0 = sequential, 1 = shuffle/Sattolo, 2 = shuffle/Fisher-Yates; seed 0 = default; large_trials e.g. 10, 3, 1)\n", argv[0]);
			return 1;
		}
	}
	if (argc > 4)	/* [v2-E8] optional large_trials */
	{
		large_trials = atoi(argv[4]);
		if (large_trials < 1 || large_trials > 100)
		{
			fprintf(stderr, "large_trials must be 1..100 (e.g. 10, 3, 1)\n");
			return 1;
		}
	}
	if (argc > 2)	/* [v2-E5] optional seed; 0 is not allowed for xorshift */
	{
		rng_state = strtoull(argv[2], NULL, 10);
		if (rng_state == 0)
			rng_state = 88172645463325252ULL;
	}
	/* [v2-E7] Open results/<label>_m<mode>_<date_time>.csv
	   label = 3rd argument, otherwise the host name. */
	if (argc > 3)
		snprintf(label, sizeof label, "%s", argv[3]);
	else if (gethostname(label, sizeof label) != 0)
		snprintf(label, sizeof label, "unknown");
	label[sizeof label - 1] = 0;
	mkdir("results", 0755);		/* fails harmlessly if it already exists */
	now_string(tbuf, sizeof tbuf, "%Y%m%d_%H%M%S");
	/* [v2-E8] '_t<large_trials>' added to the name.  was: "results/%s_m%d_%s.csv" */
	snprintf(fname, sizeof fname, "results/%s_m%d_t%d_%s.csv", label, FISHER_YATES_SHUFFLE, large_trials, tbuf);
	csv_fp = fopen(fname, "w");
	if (csv_fp)
		fprintf(stderr, "saving to %s\n", fname);
	else
		fprintf(stderr, "warning: cannot create %s, terminal output only\n", fname);
	gettimeofday(&prog_start, NULL);

	/* [v2-E7] All '#' lines below go to the terminal AND the CSV file (out()). */
	out("# program: check_size_with_shuffle_edit_v2_fast (ELEC554 Cache Break)\n");	/* [v2-E8] */
	out("# command:");
	for (i = 0; i < argc; i++)
		out(" %s", argv[i]);
	out("\n");
	write_sysinfo();	/* [v2-E7] date, host, OS, CPU, caches, load, ... */

	out("# mode: FISHER_YATES_SHUFFLE = %d\n", FISHER_YATES_SHUFFLE);	/* [v2-E4] record the mode in the CSV */
	out("# seed: %llu\n", (unsigned long long)rng_state);		/* [v2-E5] record the seed in the CSV */
	/* [v2-E7] record all settings */
	/* [v2-E8] + large_trials */
	out("# settings: repeats=%d trials=%d large_trials=%d min_iterations=%d laps=%d size_bytes=%d..%d\n",
		repeats, number_of_trials, large_trials, iterations, laps,
		(min_size / 2 + (min_size - min_size / 2) / 4) * bytes_per_pointer_to_int,
		maxSize * bytes_per_pointer_to_int);
	out("# strides_elems:");
	for (s = 0; s < num_strides; s++)
		out(" %d", strides[s]);
	out("\n");

	/* [v2-E3] Lines starting with '#' are comments for the plotting script. */
	out("# Our array holds pointer to ints and they have a width of %d bytes...\n", bytes_per_pointer_to_int);

    /* to get around timer inaccuracies, we perform each test multiple
       times and take the lowest time */

    /* we need to ensure that the optimizer can't eliminate all of this
       as dead code, so we need to set up a test at the end of the code
       that will make it look like the "next" pointer has an important
       value; while a human could reason through the code and figure
       out that it's all useless, most optimizers cannot */
    setup_int_ptr = (&setup_int);
    does_not_equal_next = &setup_int_ptr;

    /* run through all of the sizes of arrays */
	
	/* [v2-E3] CSV header. The first two columns are the original output
	   (size in bytes, runtime in seconds); the rest are new.
	   was: printf("     Size       Runtime\n");
	        printf("    (bytes)    (seconds) \n"); */
	/* [v2-E6][v2-E7] + columns 'run' and 'cpu' at the end */
	out("size_bytes,runtime_s,shuffle,stride_elems,stride_bytes,nodes,iters,ns_per_access,run,cpu,trials\n");	/* [v2-E8] + trials */

	/* [v2-E6] Repeat the whole sweep 'repeats' times (inner code unchanged). */
	for (run = 1; run <= repeats; run++)
	{
	size = min_size;	/* [v2-E6] restart the size sweep */
	now_string(tbuf, sizeof tbuf, "%Y-%m-%d %H:%M:%S");
	out("# run %d start: %s\n", run, tbuf);
	fprintf(stderr, "run %d/%d ...\n", run, repeats);	/* progress (terminal only) */

    while (size <= maxSize) /* We do this to limit the number of tests we do */
    {
	/* We will be doubling 'size' every iteration.  To help generate several
	 more samples, we split the range from the last_size to this size.  We
	 calculate three points (plus one for the current size) that are the 
	 array sizes that we are going to check */
	int last_size = size/2;
	int size_delta = size-last_size;
	int quarter_of_delta = size_delta/4;
	int first_quarter = last_size+(1*quarter_of_delta);
	int half = last_size+(2*quarter_of_delta);
	int three_quarters = last_size+(3*quarter_of_delta);
	int points[] = {first_quarter, half, three_quarters, size};
	int num_array_indices;

	/* test each array size */	
for (i = 0; i < 4; i++)
	{
	    int test_size = points[i];
		
		/* We allocate a piece of memory that is the size of the largest test
		 we will run.  This gives us a large block of valid addresses we can
		 use in our cache experiments. */
		
	    int ***test_array = malloc(sizeof(int **)*test_size);
		int *test_array_index = malloc(test_size * sizeof (int)); /* Allocate array for the test array indices. */

		/* [v2-E1] For each stride, re-link the SAME array (allocated once per size). */
		for (s = 0; s < num_strides; s++)
		{
		stride = strides[s];
		if (test_size / stride < 2)	/* need at least 2 nodes to form a cycle */
			continue;

	    /* first, allocate the array; make each entry point to
	       the next entry; this keeps the optimizer from discovering
	       that this is useless code (which it would delete!) */
		
		/* Our test array is a portion of the max_test_array */
		/* We also keep track of the indexes j in the test array.  We use	  */
		/* this in the optional scrambler.									  */
	    for (j=0, k=0; j<(test_size);j+=stride, k++)
		{
			test_array[j] = (int **)(&(test_array[(j+stride)%test_size]));
			test_array_index[k] = (j+stride)%test_size; /* This is capturing the test array indices we used. */
		}
		num_array_indices = k;	/* This is how many array indices we have. */
		
		/* make sure that last entry points to the first to create
		 the circular list of accesses */
	    if (test_array[j-stride] != (int **)(&test_array[0]))
			test_array[j-stride] = (int**)(&test_array[0]);
		
		/* Scramble the list of test array indices using the Fisher-Yates shuffle */
				
		if (FISHER_YATES_SHUFFLE)
		{
			int temporary;
			int m_index;
			int random_i_index;
			
			/* We first shuffle the indices we used in the test_array...*/
			
			/* 1. Start with a list of elements, 0, ... n-1 and let m = n-1.
			   2. Pick a random number i between 0 and m inclusive.
			   3. Swap the ith and mth numbers in the list.
			   4. Decrease m by one.
			   5. Go to step 2 until m = 0. */
			
			for (m_index = num_array_indices - 1; m_index > 0; m_index--)
			{
				/* Select a random i index betwenn 0 and m_index...*/
				/* [v2-E5b] NOTE: the original line, rand()%m_index, picks i in
				   0..m_index-1 (EXCLUSIVE). That is Sattolo's algorithm, not the
				   Fisher-Yates described in steps 1-5 above (0..m inclusive).
				   Mode 1 keeps the original (Sattolo); mode 2 is true Fisher-Yates.
				   Both visit every node once per lap, because the cycle is built
				   from the shuffled ORDER below, not from the permutation itself.
				   [v2-E5]  rand() -> xorshift64().
				   was: random_i_index = rand()%m_index; */
				if (FISHER_YATES_SHUFFLE == 2)
					random_i_index = (int)(xorshift64() % (uint64_t)(m_index + 1));	/* Fisher-Yates */
				else
					random_i_index = (int)(xorshift64() % (uint64_t)m_index);	/* Sattolo (original) */
				
				/* Swap the random i index and the m_index ...*/
				temporary = test_array_index[m_index];
				test_array_index[m_index] = test_array_index[random_i_index];
				test_array_index[random_i_index] = temporary;				
			}
						
			/* Now we shuffle the test_array according to the shuffled
			   test_array_index[] */
			
			for (j = 0, k = 0; j < test_size; j += stride, k++)
				test_array[test_array_index[k]] = (int **)(&(test_array[test_array_index[(k+1)%num_array_indices]]));
			
			/* make sure that last entry points to the first to create
			 the circular list of accesses */
			if (test_array[test_array_index[num_array_indices-1]] != (int **)(&test_array[test_array_index[0]]))
				test_array[test_array_index[num_array_indices-1]] = (int **)(&test_array[test_array_index[0]]);
		}
			
		/* [v2-E2] Make every trial walk the whole list at least 'laps' times,
		   so the working set really is the printed size. */
		iters = laps * num_array_indices;
		if (iters < iterations)
			iters = iterations;

		/* [v2-E2] Warm-up: one full lap, not timed (like CSAPP run()). */
		next = (int **)test_array[0];
		for (j = 0; j < num_array_indices; j++)
			next = (int **)*next;
		sink_next = next;	/* [v2-E0] keep the warm-up alive at -O2 */

	    lowest_time = 1000.0;

		/* [v2-E8] Large points (more than the minimum 1M accesses) use
		   large_trials; small points keep number_of_trials. */
		trials_now = (iters > iterations) ? large_trials : number_of_trials;

		/* To help get more stable resuts, we run the test number_of_trials
		 times in order to remove outliers in timing the runs. */
	    for (k=0;k<trials_now;k++)	/* [v2-E8] was: k<number_of_trials */
	    {
		/* iterate through the array */
			next = (int **)test_array[0];
			
		/* get the time we start */
		gettimeofday(&timer_start, NULL);
		
		/***********************************************************************
		 This is the raison d'etre of the application.  We use the elements in
		 the array as the address to the next element in the array.
		 
		 We expect this to perform at least one memory access per cycle.  The
		 access will be as wide as a pointer to an int.
		 **********************************************************************/
		for (j=0;j<iters;j++)	/* [v2-E2] was: j<iterations */
		    next = (int **)*next;

		/* get the time we stop */
		gettimeofday(&timer_end, NULL);

		/* [v2-E0] Store 'next' to a volatile after EVERY trial so the optimizer
		   cannot drop the timed loop (after the timer, so it is not measured). */
		sink_next = next;

		/* convert the time to a number we can understand i.e. seconds */
		start = timer_start.tv_sec + (timer_start.tv_usec/TICKS_PER_SECOND);
		finish = timer_end.tv_sec + (timer_end.tv_usec/TICKS_PER_SECOND);
		time = finish-start;
		if (time < lowest_time)
		    lowest_time = time;
	    }

		/* Print out the cache size 'points[i]' being tested (in bytes) and the time to perform 'iters' accesses in seconds. */
		/* [v2-E3] One CSV row per (size, stride).
		   ns_per_access = lowest_time / iters * 1e9 : comparable across strides,
		   sizes and platforms (runtime_s alone is not, since iters varies).
		   was: fprintf(stdout, " %10d\t %1.8f\n", points[i]*bytes_per_pointer_to_int, lowest_time); */
		/* [v2-E7] fprintf(stdout, ...) -> out(...): terminal AND CSV file */
		out("%d,%.8f,%d,%d,%d,%d,%d,%.4f,%d,%d,%d\n",	/* [v2-E8] + trials */
			points[i]*bytes_per_pointer_to_int,	/* size_bytes   (original column) */
			lowest_time,				/* runtime_s    (original column) */
			FISHER_YATES_SHUFFLE,			/* shuffle      0 = sequential, 1 = Sattolo, 2 = Fisher-Yates */
			stride,					/* stride_elems */
			stride*bytes_per_pointer_to_int,	/* stride_bytes (differs if pointer != 8B) */
			num_array_indices,			/* nodes        elements actually in the cycle */
			iters,					/* iters        accesses per trial */
			lowest_time / iters * 1e9,		/* ns_per_access */
			run,					/* run          [v2-E6] 1..repeats */
			current_cpu(),				/* cpu          [v2-E7] core used (-1 = unknown) */
			trials_now);				/* trials       [v2-E8] trials used for this row */
		if (csv_fp)
			fflush(csv_fp);	/* [v2-E7] keep data even if the run is stopped */
		} /* [v2-E1] end of stride loop */

	    free(test_array);
		free(test_array_index);
	}
	size*=2; /* Let's double the size of the arrays we use on the next pass. */
    }
	} /* [v2-E6] end of repeats loop */
    if (next == does_not_equal_next)
    {	/* [v2-E7] braces added only to silence a -Wmisleading-indentation warning */
	fprintf(stderr, "This should never print.\n");
    }

	/* [v2-E7] Summary at the end of the file */
	gettimeofday(&prog_end, NULL);
	now_string(tbuf, sizeof tbuf, "%Y-%m-%d %H:%M:%S");
	out("# date_end: %s\n", tbuf);
	out("# total_seconds: %.1f\n", (prog_end.tv_sec - prog_start.tv_sec) + (prog_end.tv_usec - prog_start.tv_usec) / TICKS_PER_SECOND);
	out("# cpu_at_end: %d\n", current_cpu());
	print_loadavg("end");
	if (csv_fp)
	{
		fclose(csv_fp);
		fprintf(stderr, "saved %s\n", fname);
	}

	return 0;
 } /* main */
