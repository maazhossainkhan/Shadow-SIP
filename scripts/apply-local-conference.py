#!/usr/bin/env python3
"""Strict source patch for Shadow-SIP local 3-way audio on Android/Windows."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / "sdk" / "Medut-SDK"
APP = ROOT / "upstream" / "medut-softphone"


def replace_once(path: Path, old: str, new: str, label: str, marker: str = "") -> None:
    current = path.read_text(encoding="utf-8")
    if marker and marker in current:
        return
    if new in current:
        return  # already applied (old may be a substring of new)
    found = current.count(old)
    if found != 1:
        raise SystemExit(f"{label}: expected one patch anchor, found {found}: {path}")
    path.write_text(current.replace(old, new, 1), encoding="utf-8", newline="\n")


def patch_sdk() -> None:
    # vcpkg static zlib naming varies by version/triplet: libzs.lib, zs.lib
    # or zlib.lib. Pick the first that exists instead of assuming one name.
    replace_once(SDK / "scripts/build-windows.ps1",
"""# Check for zlib - vcpkg names it differently for static builds
$ZlibLib = Join-Path $VcpkgLibs "zlib.lib"
if (-not (Test-Path $ZlibLib)) {
    # Try the static naming convention (zs.lib for static)
    $ZlibLib = Join-Path $VcpkgLibs "zs.lib"
}""",
"""# Check for zlib - vcpkg names it differently for static builds
$ZlibLib = $null
foreach ($ZlibName in @("libzs.lib", "zs.lib", "zlib.lib")) {
    $ZlibCandidate = Join-Path $VcpkgLibs $ZlibName
    if (Test-Path $ZlibCandidate) {
        $ZlibLib = $ZlibCandidate
        break
    }
}
if (-not $ZlibLib) {
    $ZlibLib = Join-Path $VcpkgLibs "libzs.lib"
}""", "windows zlib library name variants")

    c = SDK / "src/audio/external.c"
    replace_once(c,
"""#include "../core/medut_internal.h" """.rstrip(),
"""#include "../core/medut_internal.h"
#include "../media/mdt_media.h" """.rstrip(), "audio owner lookup")

    replace_once(c,
"""struct mdt_ausrc_st {
	struct le        le;      /* member of s_srcl, newest last */
	struct mdt_ausrc_prm prm;
	mdt_ausrc_read_h    *rh;
	void            *arg;
	struct aubuf    *ab;
	int16_t         *frame;   /* one ptime of samples, handed to rh */
	size_t           sampc;
};""",
"""struct mdt_ausrc_st {
	struct le        le;      /* member of s_srcl, newest last */
	struct mdt_ausrc_prm prm;
	mdt_ausrc_read_h    *rh;
	void            *arg;
	struct aubuf    *ab;
	int16_t         *frame;   /* one ptime of samples, handed to rh */
	int16_t         *peer_frame; /* other caller PCM, capture thread only */
	size_t           sampc;
};""", "capture source peer scratch frame")

    replace_once(c,
"""	st->frame = mem_zalloc(st->sampc * 2, NULL);
	if (!st->frame) {
		err = ENOMEM;
		goto out;
	}""",
"""	st->frame = mem_zalloc(st->sampc * 2, NULL);
	if (!st->frame) {
		err = ENOMEM;
		goto out;
	}
	st->peer_frame = mem_zalloc(st->sampc * 2, NULL);
	if (!st->peer_frame) {
		err = ENOMEM;
		goto out;
	}""", "allocate capture peer scratch frame")

    media_header = SDK / "src/media/mdt_media.h"
    replace_once(media_header,
"""int mdt_aurecv_alloc(struct mdt_audio_recv **aupp, const struct mdt_config_audio *cfg,
\t\t size_t sampc, uint32_t ptime);""",
"""int mdt_aurecv_alloc(struct mdt_audio_recv **aupp, const struct mdt_config_audio *cfg,
\t\t size_t sampc, uint32_t ptime);
void mdt_aurecv_set_owner(struct mdt_audio_recv *ar, void *owner);
void *mdt_aurecv_owner(const struct mdt_audio_recv *ar);""", "audio owner API")

    aurecv = SDK / "src/media/aureceiver.c"
    replace_once(aurecv,
"""struct mdt_audio_recv {
\tenum aufmt fmt;""",
"""struct mdt_audio_recv {
\tvoid *owner;                  /* parent struct mdt_audio for local mixing */
\tenum aufmt fmt;""", "audio receiver owner field")
    replace_once(aurecv,
"""};\n\n\nstatic void destructor(void *arg)""",
"""};\n\n\nvoid mdt_aurecv_set_owner(struct mdt_audio_recv *ar, void *owner)\n{\n\tif (ar)\n\t\tar->owner = owner;\n}\n\n\nvoid *mdt_aurecv_owner(const struct mdt_audio_recv *ar)\n{\n\treturn ar ? ar->owner : NULL;\n}\n\n\nstatic void destructor(void *arg)""", "audio receiver owner accessors")

    audio = SDK / "src/media/audio.c"
    replace_once(audio,
"""\terr = mdt_aurecv_alloc(&a->aur, &a->cfg, AUDIO_SAMPSZ, ptime);\n\tif (err)\n\t\tgoto out;""",
"""\terr = mdt_aurecv_alloc(&a->aur, &a->cfg, AUDIO_SAMPSZ, ptime);\n\tif (err)\n\t\tgoto out;\n\tmdt_aurecv_set_owner(a->aur, a);""", "attach audio receiver owner")

    replace_once(c,
"""struct mdt_auplay_st {
\tstruct le         le;     /* member of s_playl, newest last */
\tstruct mdt_auplay_prm prm;
\tmdt_auplay_write_h   *wh;
\tvoid             *arg;
};""",
"""struct mdt_auplay_st {
\tstruct le         le;     /* member of s_playl, newest last */
\tstruct mdt_auplay_prm prm;
\tmdt_auplay_write_h   *wh;
\tvoid             *arg;
\tint16_t          *frame;  /* reusable scratch frame for local mixing */
\tsize_t            sampc;
\tstruct aubuf     *crossbuf; /* decoded remote audio for the opposite call */
};""", "playback state")

    replace_once(c,
"""static RE_ATOMIC bool s_ready;
static struct list    s_srcl;    /* struct mdt_ausrc_st  */
static struct list    s_playl;   /* struct mdt_auplay_st */""",
"""static RE_ATOMIC bool s_ready;
static struct list    s_srcl;       /* struct mdt_ausrc_st  */
static struct list    s_playl;      /* struct mdt_auplay_st */
static bool           s_conference; /* guarded by s_lock */""", "conference flag")

    replace_once(c,
"""static size_t nsamp_for(uint32_t srate, uint8_t ch, uint32_t ptime)
{
	return (size_t)srate * ch * (ptime ? ptime : 20) / 1000;
}""",
"""static size_t nsamp_for(uint32_t srate, uint8_t ch, uint32_t ptime)
{
	return (size_t)srate * ch * (ptime ? ptime : 20) / 1000;
}

static uint32_t normal_ptime(uint32_t ptime)
{
	return ptime ? ptime : 20;
}

static bool same_audio_format(int fmt_a, uint32_t rate_a, uint8_t ch_a,
                               uint32_t ptime_a, int fmt_b, uint32_t rate_b,
                               uint8_t ch_b, uint32_t ptime_b)
{
	return fmt_a == fmt_b && rate_a == rate_b && ch_a == ch_b &&
	       normal_ptime(ptime_a) == normal_ptime(ptime_b);
}

/* Find the playback opened for a given mdt_audio receive stream. */
static struct mdt_auplay_st *play_for_owner(void *owner)
{
	struct le *le;
	struct mdt_auplay_st *found = NULL;

	for (le = list_head(&s_playl); le; le = le->next) {
		struct mdt_auplay_st *play = list_ledata(le);
		if (mdt_aurecv_owner(play->arg) == owner) {
			if (found)
				return NULL;
			found = play;
		}
	}
	return found;
}

/* Capture source A must consume the decoded playback stream belonging to B. */
static struct mdt_auplay_st *peer_play_for_source(const struct mdt_ausrc_st *src)
{
	struct le *le;
	struct mdt_auplay_st *found = NULL;

	for (le = list_head(&s_srcl); le; le = le->next) {
		struct mdt_ausrc_st *other = list_ledata(le);
		if (other == src)
			continue;
		struct mdt_auplay_st *play = play_for_owner(other->arg);
		if (!play)
			return NULL;
		if (found)
			return NULL;
		found = play;
	}
	return found;
}

/* Called with s_lock held. Enable only two full-duplex calls with matching PCM. */
static bool conference_format_valid_locked(void)
{
	struct mdt_ausrc_st *src[2] = {NULL, NULL};
	struct mdt_auplay_st *play[2] = {NULL, NULL};
	struct le *le;
	unsigned ns = 0;

	for (le = list_head(&s_srcl); le; le = le->next) {
		if (ns >= 2)
			return false;
		src[ns++] = list_ledata(le);
	}
	if (ns != 2 || !src[0]->arg || !src[1]->arg ||
	    src[0]->arg == src[1]->arg || !src[0]->peer_frame ||
	    !src[1]->peer_frame)
		return false;

	play[0] = play_for_owner(src[0]->arg);
	play[1] = play_for_owner(src[1]->arg);
	if (!play[0] || !play[1] || play[0] == play[1] ||
	    !play[0]->frame || !play[1]->frame ||
	    !play[0]->crossbuf || !play[1]->crossbuf ||
	    peer_play_for_source(src[0]) != play[1] ||
	    peer_play_for_source(src[1]) != play[0])
		return false;

	return
		same_audio_format(src[0]->prm.fmt, src[0]->prm.srate,
				  src[0]->prm.ch, src[0]->prm.ptime,
				  src[1]->prm.fmt, src[1]->prm.srate,
				  src[1]->prm.ch, src[1]->prm.ptime) &&
		same_audio_format(play[0]->prm.fmt, play[0]->prm.srate,
				  play[0]->prm.ch, play[0]->prm.ptime,
				  play[1]->prm.fmt, play[1]->prm.srate,
				  play[1]->prm.ch, play[1]->prm.ptime) &&
		same_audio_format(src[0]->prm.fmt, src[0]->prm.srate,
				  src[0]->prm.ch, src[0]->prm.ptime,
				  play[0]->prm.fmt, play[0]->prm.srate,
				  play[0]->prm.ch, play[0]->prm.ptime);
}

/* Mix the already-decoded peer frame into the local speaker buffer. */
static void mix_one_playback(struct mdt_auplay_st *st, int16_t *pcm,
                             size_t nsamp)
{
	for (size_t i = 0; i < nsamp; ++i) {
		int32_t mixed = (int32_t)pcm[i] + (int32_t)st->frame[i];
		pcm[i] = (int16_t)(mixed / 2);
	}
}

/* Feed microphone plus the other caller into this call's encoder FIFO. */
static int push_one_source(struct mdt_ausrc_st *st,
                           struct mdt_auplay_st *peer_play,
                           const int16_t *pcm, size_t nsamp)
{
	struct auframe af, peer_af;
	int err;

	if (!st->prm.ch || nsamp % st->prm.ch)
		return EINVAL;

	auframe_init(&af, AUFMT_S16LE, (void *)pcm, nsamp,
	             st->prm.srate, st->prm.ch);
	af.timestamp = tmr_jiffies_usec();
	err = aubuf_write_auframe(st->ab, &af);
	if (err)
		return err;

	while (aubuf_cur_size(st->ab) >= st->sampc * sizeof(int16_t)) {
		size_t before = aubuf_cur_size(st->ab);
		auframe_init(&af, AUFMT_S16LE, st->frame, st->sampc,
		             st->prm.srate, st->prm.ch);
		aubuf_read_auframe(st->ab, &af);
		if (aubuf_cur_size(st->ab) >= before)
			break;

		if (peer_play) {
			if (!peer_play->crossbuf || !st->peer_frame ||
			    peer_play->sampc != st->sampc ||
			    peer_play->prm.srate != st->prm.srate ||
			    peer_play->prm.ch != st->prm.ch)
				return EINVAL;
			auframe_init(&peer_af, AUFMT_S16LE, st->peer_frame,
			             st->sampc, st->prm.srate, st->prm.ch);
			peer_af.timestamp = tmr_jiffies_usec();
			aubuf_read_auframe(peer_play->crossbuf, &peer_af);

			/* Each remote caller hears local mic + the other remote caller. */
			for (size_t i = 0; i < st->sampc; ++i) {
				int32_t mixed = (int32_t)st->frame[i] +
				                (int32_t)st->peer_frame[i];
				st->frame[i] = (int16_t)(mixed / 2);
			}
		}

		af.timestamp = tmr_jiffies_usec();
		st->rh(&af, st->arg);
	}
	return 0;
}

/* Copy decoded RX frames to reusable buffers, feeding both opposite legs. */
static void play_one_to_buffer(struct mdt_auplay_st *st, int16_t *pcm,
                               size_t nsamp)
{
	struct auframe af;
	size_t offset = 0;

	while (offset < nsamp) {
		size_t chunk = nsamp - offset;
		if (chunk > st->sampc)
			chunk = st->sampc;
		auframe_init(&af, AUFMT_S16LE, pcm + offset, chunk,
		             st->prm.srate, st->prm.ch);
		af.timestamp = tmr_jiffies_usec();
		st->wh(&af, st->arg);
		offset += chunk;
	}
}

/* Pull both callers once, queue each for the opposite encoder, and mix locally. */
static int conference_pull(struct mdt_auplay_st *play0,
                           struct mdt_auplay_st *play1,
                           int16_t *pcm, size_t nsamp)
{
	struct auframe af0, af1;
	size_t offset = 0;
	int err;

	if (play0->prm.srate != play1->prm.srate ||
	    play0->prm.ch != play1->prm.ch ||
	    play0->prm.ch == 0 || nsamp % play0->prm.ch)
		return EINVAL;

	while (offset < nsamp) {
		size_t chunk = nsamp - offset;
		if (chunk > play0->sampc) chunk = play0->sampc;
		if (chunk > play1->sampc) chunk = play1->sampc;
		if (!chunk)
			return EINVAL;

		play_one_to_buffer(play0, pcm + offset, chunk);
		play_one_to_buffer(play1, play1->frame, chunk);

		auframe_init(&af0, AUFMT_S16LE, pcm + offset, chunk,
		             play0->prm.srate, play0->prm.ch);
		af0.timestamp = tmr_jiffies_usec();
		err = aubuf_write_auframe(play0->crossbuf, &af0);
		if (err) {
			aubuf_flush(play0->crossbuf);
			err = aubuf_write_auframe(play0->crossbuf, &af0);
			if (err) return err;
		}

		auframe_init(&af1, AUFMT_S16LE, play1->frame, chunk,
		             play1->prm.srate, play1->prm.ch);
		af1.timestamp = tmr_jiffies_usec();
		err = aubuf_write_auframe(play1->crossbuf, &af1);
		if (err) {
			aubuf_flush(play1->crossbuf);
			err = aubuf_write_auframe(play1->crossbuf, &af1);
			if (err) return err;
		}

		mix_one_playback(play1, pcm + offset, chunk);
		offset += chunk;
	}
	return 0;
}""", "mix and cross-feed received PCM")


    replace_once(c,
"""\tmtx_lock(&s_lock);
\tlist_unlink(&st->le);
\tmtx_unlock(&s_lock);

\tmem_deref(st->ab);""",
"""\tmtx_lock(&s_lock);
\tlist_unlink(&st->le);
\ts_conference = false;
\tmtx_unlock(&s_lock);

\tmem_deref(st->ab);
\tmem_deref(st->frame);
\tmem_deref(st->peer_frame);""", "capture teardown")

    replace_once(c,
"""static void auplay_destructor(void *arg)
{
\tstruct mdt_auplay_st *st = arg;

\tmtx_lock(&s_lock);
\tlist_unlink(&st->le);
\tmtx_unlock(&s_lock);
}""",
"""static void auplay_destructor(void *arg)
{
\tstruct mdt_auplay_st *st = arg;

\tmtx_lock(&s_lock);
\tlist_unlink(&st->le);
\ts_conference = false;
\tmtx_unlock(&s_lock);

\tmem_deref(st->crossbuf);
\tmem_deref(st->frame);
}""", "playback teardown")

    replace_once(c,
"""static int ext_play_alloc(struct mdt_auplay_st **stp, const struct mdt_auplay *ap,
                          struct mdt_auplay_prm *prm, const char *device,
                          mdt_auplay_write_h *wh, void *arg)
{
	struct mdt_auplay_st *st;
	(void)ap; (void)device;""",
"""static int ext_play_alloc(struct mdt_auplay_st **stp, const struct mdt_auplay *ap,
                          struct mdt_auplay_prm *prm, const char *device,
                          mdt_auplay_write_h *wh, void *arg)
{
	struct mdt_auplay_st *st;
	int err = 0;
	(void)ap; (void)device;""", "declare playback allocation error")

    replace_once(c,
"""\tst->wh  = wh;
\tst->arg = arg;
\tst->prm = *prm;

\tmtx_lock(&s_lock);""",
"""	st->wh    = wh;
	st->arg   = arg;
	st->prm   = *prm;
	st->sampc = nsamp_for(prm->srate, prm->ch, prm->ptime);
	if (!st->sampc) {
		mem_deref(st);
		return EINVAL;
	}
	st->frame = mem_zalloc(st->sampc * sizeof(int16_t), NULL);
	if (!st->frame) {
		mem_deref(st);
		return ENOMEM;
	}
	err = aubuf_alloc(&st->crossbuf,
			  st->sampc * sizeof(int16_t),
			  nsamp_for(prm->srate, prm->ch, 500) * sizeof(int16_t));
	if (err) {
		mem_deref(st);
		return err;
	}
	aubuf_set_live(st->crossbuf, true);

	mtx_lock(&s_lock);""", "playback scratch frame")

    replace_once(c,
"""int medut_audio_external_push(const int16_t *pcm, size_t nsamp)
{
\tstruct auframe af;
\tint err;

\tif (!pcm || !nsamp)
\t\treturn EINVAL;
\tif (!re_atomic_rlx(&s_ready))
\t\treturn ENODEV;

\tmtx_lock(&s_lock);

\tstruct mdt_ausrc_st *st = cur_src();
\tif (!st) {
\t\t/* No call is capturing. Not an error the app can act on — it
\t\t * simply pushed between calls — so say so quietly. */
\t\tmtx_unlock(&s_lock);
\t\treturn ENODEV;
\t}

\tif (nsamp % st->prm.ch) {
\t\t/* A partial frame would silently shift every later sample into
\t\t * the wrong channel, which sounds like garbage rather than like
\t\t * a bug.  Say so instead. */
\t\tmtx_unlock(&s_lock);
\t\treturn EINVAL;
\t}

\tauframe_init(&af, AUFMT_S16LE, (void *)pcm, nsamp,
\t             st->prm.srate, st->prm.ch);
\taf.timestamp = tmr_jiffies_usec();

\terr = aubuf_write_auframe(st->ab, &af);
\tif (err) {
\t\tmtx_unlock(&s_lock);
\t\treturn err;
\t}

\t/* Hand the encoder whole frames only; it is written for a device that
\t * delivers a fixed ptime, and the app's buffer size is its own business. */
\twhile (aubuf_cur_size(st->ab) >= st->sampc * 2) {

\t\tsize_t before = aubuf_cur_size(st->ab);

\t\tauframe_init(&af, AUFMT_S16LE, st->frame, st->sampc,
\t\t             st->prm.srate, st->prm.ch);
\t\taubuf_read_auframe(st->ab, &af);

\t\t/* aubuf hands back silence without draining while it is still
\t\t * pre-filling.  Bail rather than spin: this runs on the app's
\t\t * realtime capture thread holding s_lock, so a spin here wedges
\t\t * the device teardown path with it. */
\t\tif (aubuf_cur_size(st->ab) >= before)
\t\t\tbreak;

\t\taf.timestamp = tmr_jiffies_usec();

\t\tst->rh(&af, st->arg);
\t}

\tmtx_unlock(&s_lock);
\treturn 0;
}""",
"""int medut_audio_external_set_conference(bool enable)
{
\tint err = 0;

\tif (!re_atomic_rlx(&s_ready))
\t\treturn enable ? ENODEV : 0;

\tmtx_lock(&s_lock);
\tif (enable) {
\t\tif (!conference_format_valid_locked())
\t\t\terr = EINVAL;
\t\telse
\t\t\ts_conference = true;
\t}
\telse {
\t\ts_conference = false;
\t}
\tmtx_unlock(&s_lock);
\treturn err;
}

int medut_audio_external_push(const int16_t *pcm, size_t nsamp)
{
\tint err = 0;

\tif (!pcm || !nsamp)
\t\treturn EINVAL;
\tif (!re_atomic_rlx(&s_ready))
\t\treturn ENODEV;

\tmtx_lock(&s_lock);

\tif (s_conference && !conference_format_valid_locked())
\t\ts_conference = false;

\tif (s_conference) {
\t\tstruct le *le;
\t\tunsigned count = 0;
\t\tfor (le = list_head(&s_srcl); le; le = le->next) {
\t\t\tstruct mdt_ausrc_st *st = list_ledata(le);
\t\t\t++count;
\t\t\terr = push_one_source(st, peer_play_for_source(st), pcm, nsamp);
\t\t\tif (err)
\t\t\t\tbreak;
\t\t}
\t\tif (!err && count != 2)
\t\t\terr = ENODEV;
\t}
\telse {
\t\tstruct mdt_ausrc_st *st = cur_src();
\t\tif (!st)
\t\t\terr = ENODEV;
\t\telse
\t\t\terr = push_one_source(st, NULL, pcm, nsamp);
\t}

\tmtx_unlock(&s_lock);
\treturn err;
}""", "capture fan-out")

    replace_once(c,
"""int medut_audio_external_pull(int16_t *pcm, size_t nsamp)
{
\tstruct auframe af;

\tif (!pcm || !nsamp)
\t\treturn EINVAL;

\t/* Silence, not stale audio, whenever there is nothing to play: the app
\t * hands this straight to the speaker and must always get a full buffer
\t * back, call or no call. */
\tmemset(pcm, 0, nsamp * 2);

\tif (!re_atomic_rlx(&s_ready))
\t\treturn ENODEV;

\tmtx_lock(&s_lock);

\tstruct mdt_auplay_st *st = cur_play();
\tif (!st) {
\t\tmtx_unlock(&s_lock);
\t\treturn ENODEV;
\t}

\tif (nsamp % st->prm.ch) {
\t\tmtx_unlock(&s_lock);
\t\treturn EINVAL;
\t}

\tauframe_init(&af, AUFMT_S16LE, pcm, nsamp, st->prm.srate, st->prm.ch);
\tst->wh(&af, st->arg);

\tmtx_unlock(&s_lock);
\treturn 0;
}""",
"""int medut_audio_external_pull(int16_t *pcm, size_t nsamp)
{
\tint err = 0;\n\n\tif (!pcm || !nsamp)
\t\treturn EINVAL;

\t/* Always hand the platform a complete buffer, silence between calls. */
\tmemset(pcm, 0, nsamp * sizeof(int16_t));

\tif (!re_atomic_rlx(&s_ready))
\t\treturn ENODEV;

\tmtx_lock(&s_lock);

\tif (s_conference && !conference_format_valid_locked())
\t\ts_conference = false;

\tif (s_conference) {
\t\tstruct mdt_auplay_st *play[2] = {NULL, NULL};
\t\tstruct le *le;
\t\tunsigned count = 0;

\t\tfor (le = list_head(&s_playl); le; le = le->next) {
\t\t\tif (count >= 2) {
\t\t\t\tcount = 3;
\t\t\t\tbreak;
\t\t\t}
\t\t\tplay[count++] = list_ledata(le);
\t\t}

\t\tif (count != 2 || !play[0]->prm.ch || !play[1]->prm.ch ||
\t\t    nsamp % play[0]->prm.ch || nsamp % play[1]->prm.ch) {
\t\t\ts_conference = false;
\t\t\tmtx_unlock(&s_lock);
\t\t\treturn ENODEV;
\t\t}

		err = conference_pull(play[0], play[1], pcm, nsamp);
		if (err) {
			memset(pcm, 0, nsamp * sizeof(int16_t));
			s_conference = false;
		}
\t}
\telse {
\t\tstruct mdt_auplay_st *st = cur_play();
\t\tstruct auframe af;
\t\tif (!st) {
\t\t\tmtx_unlock(&s_lock);
\t\t\treturn ENODEV;
\t\t}
\t\tif (!st->prm.ch || nsamp % st->prm.ch) {
\t\t\tmtx_unlock(&s_lock);
\t\t\treturn EINVAL;
\t\t}
\t\tauframe_init(&af, AUFMT_S16LE, pcm, nsamp,
\t\t             st->prm.srate, st->prm.ch);
\t\tst->wh(&af, st->arg);
\t}

\tmtx_unlock(&s_lock);
\treturn 0;
}""", "playback mix")

    replace_once(c,
"""\tmtx_lock(&s_lock);
\tlist_clear(&s_srcl);
\tlist_clear(&s_playl);
\tmtx_unlock(&s_lock);""",
"""\tmtx_lock(&s_lock);
\ts_conference = false;
\tlist_clear(&s_srcl);
\tlist_clear(&s_playl);
\tmtx_unlock(&s_lock);""", "reset mixer on shutdown")

    header = SDK / "include/medut.h"
    replace_once(header,
"""MEDUT_EXPORT int medut_audio_use_external(bool enable);

/**
 * Give the stack captured microphone audio.""",
"""MEDUT_EXPORT int medut_audio_use_external(bool enable);

/**
 * Enable a device-local two-call conference on an app-owned audio device.
 * The same microphone PCM is sent to both SIP legs and both decoded streams
 * are mixed locally for playback; no PBX conference room is involved.
 * Requires exactly two compatible full-duplex S16LE media streams.
 * Returns 0, ENODEV if the app-owned device is inactive, or EINVAL until
 * both calls have opened matching audio formats. Passing false disables it.
 */
MEDUT_EXPORT int medut_audio_external_set_conference(bool enable);

/**
 * Give the stack captured microphone audio.""", "public SDK header")

    jni = SDK / "platform/android/audio_external_jni.c"
    replace_once(jni,
"""JNIEXPORT void JNI_FN(nativeSetVoicePath)(JNIEnv *env, jclass cls,
                                          jboolean active)
{
\t(void)env; (void)cls;
\tmedut_audio_external_set_voice_path(active == JNI_TRUE);
}""",
"""JNIEXPORT void JNI_FN(nativeSetVoicePath)(JNIEnv *env, jclass cls,
                                          jboolean active)
{
\t(void)env; (void)cls;
\tmedut_audio_external_set_voice_path(active == JNI_TRUE);
}

JNIEXPORT jint JNI_FN(nativeSetConference)(JNIEnv *env, jclass cls,
                                           jboolean enable)
{
\t(void)env; (void)cls;
\treturn medut_audio_external_set_conference(enable == JNI_TRUE);
}""", "Android JNI API")

    ext = SDK / "bindings/kotlin/medut/src/main/kotlin/dev/medut/android/ExternalAudio.kt"
    replace_once(ext,
"""    private external fun nativeSetVoicePath(active: Boolean)

    /**
     * Tell the SDK whether capture runs through the platform's voice path""",
"""    private external fun nativeSetVoicePath(active: Boolean)
    private external fun nativeSetConference(enable: Boolean): Int

    /** Enable/disable local mixing of two compatible SIP call legs. */
    fun setConference(enabled: Boolean): Int =
        if (available) nativeSetConference(enabled) else ENODEV

    /**
     * Tell the SDK whether capture runs through the platform's voice path""", "Kotlin JNI bridge")

    audio = SDK / "bindings/kotlin/medut/src/main/kotlin/dev/medut/MedutAudio.kt"
    replace_once(audio,
"""    fun setExternalVoicePath(active: Boolean) = Native.audioExternalSetVoicePath(active)
}""",
"""    fun setExternalVoicePath(active: Boolean) = Native.audioExternalSetVoicePath(active)

    /** Enable the native two-call local PCM mix after both calls have media. */
    fun setConferenceMixing(enabled: Boolean) =
        gate.read(null, "medut_audio_external_set_conference") {
            check(ExternalAudio.setConference(enabled), "medut_audio_external_set_conference")
        }
}""", "Kotlin public audio API")


def patch_android_app() -> None:
    engine = APP / "android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt"
    replace_once(engine,
"""    var focused: ActiveCall? = null
        private set
    val presence = HashMap<String, String>()""",
"""    var focused: ActiveCall? = null
        private set
    private var appOwnedAudioReady = false
    private var localConference = false
    private var conferencePending = false
    val presence = HashMap<String, String>()""", "Android mixer state")

    replace_once(engine,
"""            )
            sdkUp = true
        } catch (t: Throwable) {""",
"""            )
            sdkUp = true
            appOwnedAudioReady = runCatching {
                MedutAndroid.useAppOwnedAudio(true)
                MedutAndroid.appOwnedAudioStatus["available"] == true
            }.onFailure { Log.e(TAG, "App-owned audio unavailable; local merge disabled", it) }
                .getOrDefault(false)
        } catch (t: Throwable) {""", "start shared Android audio")

    replace_once(engine,
"""    private fun setMute(ac: ActiveCall, on: Boolean) {
        runCatching { ac.call.setMuted(on) }
        ac.muted = on
        push()
    }

    private fun hold(ac: ActiveCall) {
        if (ac.phase != Phase.ACTIVE) return""",
"""    private fun setMute(ac: ActiveCall, on: Boolean) {
        val targets = if (localConference) calls.toList() else listOf(ac)
        targets.forEach {
            runCatching { it.call.setMuted(on) }
            it.muted = on
        }
        push()
    }

    private fun hold(ac: ActiveCall) {
        if (localConference || conferencePending) unmergeCalls()
        if (ac.phase != Phase.ACTIVE) return""", "Android mute and hold")

    replace_once(engine,
"""    private fun resume(ac: ActiveCall) {
        for (other in calls.toList()) if (other !== ac && other.phase == Phase.ACTIVE) hold(other)""",
"""    private fun resume(ac: ActiveCall) {
        if (localConference || conferencePending) unmergeCalls()
        for (other in calls.toList()) if (other !== ac && other.phase == Phase.ACTIVE) hold(other)""", "Android resume")

    replace_once(engine,
"""    private fun swap() {
        calls.firstOrNull { it !== focused && it.phase != Phase.INCOMING }?.let(::resume)
    }

    private fun toggleRecord(ac: ActiveCall) {""",
"""    private fun swap() {
        calls.firstOrNull { it !== focused && it.phase != Phase.INCOMING }?.let(::resume)
    }

    private fun mergeCalls() {
        if (localConference || conferencePending) return
        if (!appOwnedAudioReady) {
            notice("Local audio mixer is unavailable on this device.")
            return
        }
        val pair = calls.toList()
        if (pair.size != 2 || pair.any {
                it.phase !in listOf(Phase.ACTIVE, Phase.HELD) ||
                    it.transferOf != null || it.transferring
            }) {
            notice("Both calls must be connected before merging.")
            return
        }

        conferencePending = true
        val heldBefore = pair.filter { it.call.state == dev.medut.CallState.HELD }
        for (ac in heldBefore) {
            runCatching { ac.call.resume() }.onFailure {
                rollbackConference(heldBefore, "Could not resume both calls: ${it.message}")
                return
            }
        }
        waitForConference(pair, heldBefore, 0)
    }

    private fun waitForConference(pair: List<ActiveCall>, heldBefore: List<ActiveCall>, attempt: Int) {
        if (!conferencePending) return
        if (pair.any { !calls.contains(it) || it.call.state.isTerminal }) {
            conferencePending = false
            push()
            return
        }
        if (pair.any { it.call.state != dev.medut.CallState.ESTABLISHED }) {
            if (attempt >= 30) {
                rollbackConference(heldBefore, "Both calls did not resume in time.")
            } else {
                main.postDelayed({ waitForConference(pair, heldBefore, attempt + 1) }, 200)
            }
            return
        }

        val enabled = runCatching { Medut.audio.setConferenceMixing(true) }
        if (enabled.isSuccess) {
            conferencePending = false
            localConference = true
            pair.forEach { it.phase = Phase.ACTIVE }
            focused = focused?.takeIf { pair.contains(it) } ?: pair.first()
            push()
            pushState()
        } else if (attempt < 15) {
            // Device streams can open a few milliseconds after SIP ESTABLISHED.
            main.postDelayed({ waitForConference(pair, heldBefore, attempt + 1) }, 200)
        } else {
            rollbackConference(heldBefore, "Merge failed: both calls need compatible audio formats.")
        }
    }

    private fun rollbackConference(heldBefore: List<ActiveCall>, message: String) {
        conferencePending = false
        heldBefore.forEach {
            if (it.call.state == dev.medut.CallState.ESTABLISHED) {
                runCatching { it.call.hold() }
                it.phase = Phase.HELD
            }
        }
        notice(message)
        push()
        pushState()
    }

    private fun clearLocalConference() {
        conferencePending = false
        if (appOwnedAudioReady) runCatching { Medut.audio.setConferenceMixing(false) }
        localConference = false
    }

    private fun unmergeCalls() {
        if (!localConference && !conferencePending) return
        val pair = calls.toList()
        clearLocalConference()
        val other = pair.firstOrNull { it !== focused && it.phase == Phase.ACTIVE }
        if (other != null) hold(other)
        push()
        pushState()
    }

    private fun toggleRecord(ac: ActiveCall) {""", "Android local merge engine")

    replace_once(engine,
"""            "swap" -> swap()
            "answerWaiting" -> calls.firstOrNull { it.phase == Phase.INCOMING }?.let(::answer)""",
"""            "swap" -> swap()
            "merge" -> mergeCalls()
            "unmerge" -> unmergeCalls()
            "answerWaiting" -> calls.firstOrNull { it.phase == Phase.INCOMING }?.let(::answer)""", "Android merge actions")

    replace_once(engine,
"""    fun hangup(ac: ActiveCall) {
        ac.endedLocally = true""",
"""    fun hangup(ac: ActiveCall) {
        if (localConference || conferencePending) clearLocalConference()
        ac.endedLocally = true""", "Android call end clears mix")

    replace_once(engine,
"""    private fun finish(ac: ActiveCall, failed: Boolean, reason: String?, state: dev.medut.CallState) {
        ac.info = runCatching { ac.call.info() }.getOrNull() ?: ac.info // last chance for the final SIP status
        calls.remove(ac)""",
"""    private fun finish(ac: ActiveCall, failed: Boolean, reason: String?, state: dev.medut.CallState) {
        ac.info = runCatching { ac.call.info() }.getOrNull() ?: ac.info // last chance for the final SIP status
        calls.remove(ac)
        if (localConference || conferencePending) clearLocalConference()""", "Android peer hangup clears mix")

    replace_once(engine,
"""                f.transferOf === it -> mapOf("name" to it.title,
                    "text" to "${it.title} · ${l.label("onHold", "On hold")}",
                    "label" to l.label("complete", "Complete"), "action" to "completeTransfer")
                else -> mapOf("name" to it.title,
                    "text" to "${it.title} · ${l.label("onHold", "On hold")}",
                    "label" to l.label("swap", "Swap"), "action" to "swap")""",
"""                f.transferOf === it -> mapOf("name" to it.title,
                    "text" to "${it.title} · ${l.label("onHold", "On hold")}",
                    "label" to l.label("complete", "Complete"), "action" to "completeTransfer")
                localConference -> mapOf("name" to it.title,
                    "text" to "${l.label("merge", "Merged")} · ${it.title}",
                    "label" to l.label("unmerge", "Unmerge"), "action" to "unmerge")
                conferencePending -> mapOf("name" to it.title,
                    "text" to "${it.title} · ${l.label("connecting", "Connecting…")}",
                    "label" to l.label("merging", "Merging…"), "action" to "merge")
                pairCanMerge(f, it) -> mapOf("name" to it.title,
                    "text" to "${it.title} · ${l.label("readyToMerge", "Ready to merge")}",
                    "label" to l.label("merge", "Merge"), "action" to "merge")
                else -> mapOf("name" to it.title,
                    "text" to "${it.title} · ${l.label("onHold", "On hold")}",
                    "label" to l.label("swap", "Swap"), "action" to "swap")""", "Android merge snapshot")

    replace_once(engine,
"""    private fun setProximity(on: Boolean) {""",
"""    private fun pairCanMerge(a: ActiveCall, b: ActiveCall): Boolean =
        calls.size == 2 &&
            a.phase in listOf(Phase.ACTIVE, Phase.HELD) &&
            b.phase in listOf(Phase.ACTIVE, Phase.HELD) &&
            a.transferOf == null && b.transferOf == null &&
            !a.transferring && !b.transferring

    private fun setProximity(on: Boolean) {""", "Android merge eligibility")


def patch_desktop_app() -> None:
    engine = APP / "lib/desktop/engine.dart"
    replace_once(engine,
"""  final calls = <ActiveCall>[];
  ActiveCall? focused;
  final presence = <String, String>{};""",
"""  final calls = <ActiveCall>[];
  ActiveCall? focused;
  bool localConference = false;
  bool _conferencePending = false;
  final presence = <String, String>{};""", "Desktop mixer state")

    replace_once(engine,
"""  Future<void> _finish(ActiveCall ac, bool failed, String? reason, sdk.CallState state) async {
    if (!calls.remove(ac)) return;
    ac.autoAnswer?.cancel();""",
"""  Future<void> _finish(ActiveCall ac, bool failed, String? reason, sdk.CallState state) async {
    if (!calls.remove(ac)) return;
    if (localConference || _conferencePending) {
      localConference = false;
      _conferencePending = false;
    }
    ac.autoAnswer?.cancel();""", "Desktop call finish", marker="setConference(false)")

    replace_once(engine,
"""      case 'swap':
        final other = calls.where((c) => c != focused && c.phase != Phase.incoming).firstOrNull;
        if (other != null) await _resume(other);
      case 'answerWaiting':""",
"""      case 'swap':
        final other = calls.where((c) => c != focused && c.phase != Phase.incoming).firstOrNull;
        if (other != null) await _resume(other);
      case 'merge':
        await _mergeCalls();
      case 'unmerge':
        await _unmergeCalls();
      case 'answerWaiting':""", "Desktop action dispatch")

    replace_once(engine,
"""  Future<void> hangup(ActiveCall ac) async {
    ac.endedLocally = true;""",
"""  Future<void> hangup(ActiveCall ac) async {
    if (localConference || _conferencePending) {
      localConference = false;
      _conferencePending = false;
    }
    ac.endedLocally = true;""", "Desktop local hangup", marker="setConference(false)")

    replace_once(engine,
"""  Future<void> _setMute(ActiveCall ac, bool on) async {
    await _quiet(() => ac.call.mute(on: on));
    ac.muted = on;
    _push();
  }

  Future<void> _hold(ActiveCall ac) async {
    if (ac.phase != Phase.active) return;""",
"""  Future<void> _setMute(ActiveCall ac, bool on) async {
    final targets = localConference ? calls.toList() : <ActiveCall>[ac];
    for (final target in targets) {
      await _quiet(() => target.call.mute(on: on));
      target.muted = on;
    }
    _push();
  }

  Future<void> _hold(ActiveCall ac) async {
    if (localConference || _conferencePending) await _unmergeCalls();
    if (ac.phase != Phase.active) return;""", "Desktop mute and hold")

    replace_once(engine,
"""  Future<void> _resume(ActiveCall ac) async {
    for (final other in calls.toList()) {""",
"""  Future<void> _resume(ActiveCall ac) async {
    if (localConference || _conferencePending) await _unmergeCalls();
    for (final other in calls.toList()) {""", "Desktop resume")

    replace_once(engine,
"""  Future<void> _toggleRecord(ActiveCall ac) async {""",
"""  Future<void> _mergeCalls() async {
    if (!Platform.isWindows) {
      _notice('Local 3-way merge is supported on Windows and Android only.');
      return;
    }
    if (localConference || _conferencePending) return;
    final pair = calls.toList();
    if (pair.length != 2 || pair.any((c) =>
        (c.phase != Phase.active && c.phase != Phase.held) ||
        c.transferOf != null || c.transferring)) {
      _notice('Both calls must be connected before merging.');
      return;
    }

    _conferencePending = true;
    final heldBefore = pair.where((c) => c.phase == Phase.held).toList();
    try {
      for (final c in heldBefore) {
        await _quiet(() => c.call.resume());
      }
      var ready = false;
      for (var attempt = 0; attempt < 30 && calls.length == 2; attempt++) {
        if (pair.every((c) => calls.contains(c) && c.phase == Phase.active)) {
          ready = true;
          break;
        }
        await Future<void>.delayed(const Duration(milliseconds: 200));
      }
      if (!ready) {
        for (final c in heldBefore) {
          if (calls.contains(c) && c.phase == Phase.active) await _hold(c);
        }
        _conferencePending = false;
        _notice('Both calls did not resume in time. Merge was cancelled.');
        _push();
        return;
      }
      // Windows WASAPI uses shared-mode capture/render clients: each SIP leg
      // receives the same local microphone and Windows mixes both playbacks.
      localConference = true;
      _conferencePending = false;
      _push();
      pushState();
    } catch (e) {
      for (final c in heldBefore) {
        if (calls.contains(c) && c.phase == Phase.active) await _hold(c);
      }
      _conferencePending = false;
      _notice('Merge failed: $e');
      _push();
    }
  }

  Future<void> _unmergeCalls() async {
    if (!localConference && !_conferencePending) return;
    localConference = false;
    _conferencePending = false;
    final other = calls.where((c) => c != focused && c.phase == Phase.active).firstOrNull;
    if (other != null) await _hold(other);
    _push();
    pushState();
  }

  Future<void> _toggleRecord(ActiveCall ac) async {""", "Desktop local merge methods", marker="setConference(true)")

    replace_once(engine,
"""            : f.transferOf == other
                ? {
                    'name': other.title,
                    'text': '${other.title} · ${l.label('onHold', 'On hold')}',
                    'label': l.label('complete', 'Complete'),
                    'action': 'completeTransfer',
                  }
                : {
                    'name': other.title,
                    'text': '${other.title} · ${l.label('onHold', 'On hold')}',
                    'label': l.label('swap', 'Swap'),
                    'action': 'swap',
                  };""",
"""            : f.transferOf == other
                ? {
                    'name': other.title,
                    'text': '${other.title} · ${l.label('onHold', 'On hold')}',
                    'label': l.label('complete', 'Complete'),
                    'action': 'completeTransfer',
                  }
                : localConference
                    ? {
                        'name': other.title,
                        'text': '${l.label('merge', 'Merged')} · ${other.title}',
                        'label': l.label('unmerge', 'Unmerge'),
                        'action': 'unmerge',
                      }
                    : _conferencePending
                        ? {
                            'name': other.title,
                            'text': '${other.title} · ${l.label('connecting', 'Connecting…')}',
                            'label': l.label('merging', 'Merging…'),
                            'action': 'merge',
                          }
                        : (f.phase == Phase.active || f.phase == Phase.held) &&
                                (other.phase == Phase.active || other.phase == Phase.held)
                            ? {
                                'name': other.title,
                                'text': '${other.title} · ${l.label('readyToMerge', 'Ready to merge')}',
                                'label': l.label('merge', 'Merge'),
                                'action': 'merge',
                              }
                            : {
                                'name': other.title,
                                'text': '${other.title} · ${l.label('onHold', 'On hold')}',
                                'label': l.label('swap', 'Swap'),
                                'action': 'swap',
                              };""", "Desktop merge snapshot")

    sip = APP / "lib/sip/sip_service.dart"
    replace_once(sip,
"""    'speaker', 'earpiece', 'bluetooth', 'headset', 'hold', 'resume', 'addCall', 'transfer', 'record',
    'stopRecord', 'hide', 'onHold', 'swap', 'callDetails', 'audioOutput', 'cancel', 'complete',""",
"""    'speaker', 'earpiece', 'bluetooth', 'headset', 'hold', 'resume', 'addCall', 'transfer', 'record',
    'stopRecord', 'hide', 'onHold', 'swap', 'merge', 'unmerge', 'merging', 'readyToMerge',
    'callDetails', 'audioOutput', 'cancel', 'complete',""", "merge labels")


def patch_desktop_mixer() -> None:
    """Real cross-audio bridging for desktop merge.

    The original Medut single-call audio/codec path is untouched: the
    mixer below is additive and completely inactive until
    medut_audio_set_conference(true). While active, each leg's decoded
    RX is copied to a ring and mixed (mix-minus, resampled, saturating)
    into the other leg's TX just before encode, so the two remote
    parties hear each other and the local mic; neither hears themselves.
    """
    header = SDK / "include/medut.h"
    replace_once(header,
"""MEDUT_EXPORT int medut_audio_external_push(const int16_t *pcm, size_t nsamp);""",
"""MEDUT_EXPORT int medut_audio_external_push(const int16_t *pcm, size_t nsamp);

/**
 * Enable a device-local two-call conference on the platform audio
 * device (desktop WASAPI/CoreAudio/ALSA): each remote party hears the
 * local microphone plus the other remote party (mix-minus), and the
 * local user hears both. Inactive by default; single-call audio and
 * codec behaviour are unchanged while disabled. Passing false
 * disables it. Returns 0.
 */
MEDUT_EXPORT int medut_audio_set_conference(bool enable);""",
        "desktop conference public API")

    media_header = SDK / "src/media/mdt_media.h"
    replace_once(media_header,
"""void *mdt_aurecv_owner(const struct mdt_audio_recv *ar);
void mdt_aurecv_flush(struct mdt_audio_recv *ar);""",
"""void *mdt_aurecv_owner(const struct mdt_audio_recv *ar);
void mdt_conf_rx(void *owner, const struct auframe *af);
void mdt_aurecv_flush(struct mdt_audio_recv *ar);""",
        "conference RX tap declaration")

    aurecv = SDK / "src/media/aureceiver.c"
    replace_once(aurecv,
"""\terr = aubuf_write_auframe(ar->aubuf, af);
\tif (err)
\t\treturn err;""",
"""\terr = aubuf_write_auframe(ar->aubuf, af);
\tif (err)
\t\treturn err;

\t/* Local-conference tap: copy decoded RX for the other leg's TX.
\t * No-op while conference mixing is disabled. */
\tif (ar->owner)
\t\tmdt_conf_rx(ar->owner, af);""",
        "conference RX tap")

    audio = SDK / "src/media/audio.c"
    replace_once(audio,
"""/* RFC 6464 */
static const char *uri_aulevel = "urn:ietf:params:rtp-hdrext:ssrc-audio-level";""",
"""/* RFC 6464 */
static const char *uri_aulevel = "urn:ietf:params:rtp-hdrext:ssrc-audio-level";

/* ── Local two-call conference mixer (additive; off by default) ──────
 * While enabled, each leg's decoded RX is ring-buffered (mono S16)
 * and mixed into the other leg's TX frame just before encode:
 * mix-minus, so no party hears their own voice back. The local
 * microphone reaches both legs through the normal TX path (mute
 * still silences only the mic, the parties keep hearing each other).
 * While disabled every entry point below is a no-op and the original
 * Medut audio/codec path runs exactly as before. */
#define CONF_MAX_LEGS 4
#define CONF_RING_CAP 48000 /* mono samples: 1 s at 48 kHz */

struct conf_leg {
\tvoid *owner;
\tint16_t *ring;
\tsize_t head;  /* read index */
\tsize_t count; /* samples buffered */
\tuint32_t rate;
};

static struct conf_leg conf_legs[CONF_MAX_LEGS];
static mtx_t conf_lock;
static once_flag conf_lock_once = ONCE_FLAG_INIT;
static bool conf_enabled;

static void conf_lock_init(void)
{
\tmtx_init(&conf_lock, mtx_plain);
}

static struct conf_leg *conf_leg_for(void *owner, bool create)
{
\tstruct conf_leg *free_leg = NULL;
\tfor (int i = 0; i < CONF_MAX_LEGS; i++) {
\t\tif (conf_legs[i].owner == owner)
\t\t\treturn &conf_legs[i];
\t\tif (!conf_legs[i].owner && !free_leg)
\t\t\tfree_leg = &conf_legs[i];
\t}
\tif (!create || !free_leg)
\t\treturn NULL;
\tfree_leg->ring = mem_zalloc(CONF_RING_CAP * sizeof(int16_t), NULL);
\tif (!free_leg->ring)
\t\treturn NULL;
\tfree_leg->owner = owner;
\tfree_leg->head = free_leg->count = 0;
\tfree_leg->rate = 0;
\treturn free_leg;
}

static void conf_register(void *owner)
{
\tcall_once(&conf_lock_once, conf_lock_init);
\tmtx_lock(&conf_lock);
\t(void)conf_leg_for(owner, true);
\tmtx_unlock(&conf_lock);
}

static void conf_unregister(void *owner)
{
\tcall_once(&conf_lock_once, conf_lock_init);
\tmtx_lock(&conf_lock);
\tstruct conf_leg *leg = conf_leg_for(owner, false);
\tif (leg) {
\t\tleg->ring = mem_deref(leg->ring);
\t\tleg->owner = NULL;
\t\tleg->head = leg->count = 0;
\t\tleg->rate = 0;
\t}
\tmtx_unlock(&conf_lock);
}

int medut_audio_set_conference(bool enable)
{
\tcall_once(&conf_lock_once, conf_lock_init);
\tmtx_lock(&conf_lock);
\tconf_enabled = enable;
\tfor (int i = 0; i < CONF_MAX_LEGS; i++) {
\t\tconf_legs[i].head = conf_legs[i].count = 0;
\t}
\tmtx_unlock(&conf_lock);
\treturn 0;
}

/* Decoded RX of one leg, copied for the other leg's TX. */
void mdt_conf_rx(void *owner, const struct auframe *af)
{
\tif (!owner || !af || af->fmt != AUFMT_S16LE || !af->ch ||
\t    !af->srate || !af->sampc)
\t\treturn;
\tcall_once(&conf_lock_once, conf_lock_init);
\tmtx_lock(&conf_lock);
\tif (!conf_enabled) {
\t\tmtx_unlock(&conf_lock);
\t\treturn;
\t}
\tstruct conf_leg *leg = conf_leg_for(owner, true);
\tif (!leg) {
\t\tmtx_unlock(&conf_lock);
\t\treturn;
\t}
\tif (leg->rate != af->srate) {
\t\tleg->rate = af->srate;
\t\tleg->head = leg->count = 0;
\t}
\tconst int16_t *pcm = af->sampv;
\tsize_t frames = af->sampc / af->ch;
\tfor (size_t i = 0; i < frames; i++) {
\t\tint32_t mono = 0;
\t\tfor (uint8_t c = 0; c < af->ch; c++)
\t\t\tmono += pcm[i * af->ch + c];
\t\tmono /= af->ch;
\t\tif (leg->count >= CONF_RING_CAP) {
\t\t\tleg->head = (leg->head + 1) % CONF_RING_CAP;
\t\t\tleg->count--;
\t\t}
\t\tleg->ring[(leg->head + leg->count) % CONF_RING_CAP] =
\t\t\t(int16_t)mono;
\t\tleg->count++;
\t}
\t/* Bound cross-leg delay: past 200 ms buffered, drop to 100 ms. */
\tsize_t max_keep = leg->rate / 5;
\tsize_t keep = leg->rate / 10;
\tif (leg->count > max_keep && leg->count > keep) {
\t\tsize_t drop = leg->count - keep;
\t\tleg->head = (leg->head + drop) % CONF_RING_CAP;
\t\tleg->count -= drop;
\t}
\tmtx_unlock(&conf_lock);
}

static int16_t conf_sat(int32_t v)
{
\tif (v > 32767) return 32767;
\tif (v < -32768) return -32768;
\treturn (int16_t)v;
}

/* Mix the peer leg's decoded audio into this leg's TX frame. */
static void conf_tx_mix(struct mdt_audio *a, struct auframe *af)
{
\tif (!af || af->fmt != AUFMT_S16LE || !af->ch || !af->srate ||
\t    !af->sampc)
\t\treturn;
\tcall_once(&conf_lock_once, conf_lock_init);
\tmtx_lock(&conf_lock);
\tif (!conf_enabled) {
\t\tmtx_unlock(&conf_lock);
\t\treturn;
\t}
\tstruct conf_leg *peer = NULL;
\tfor (int i = 0; i < CONF_MAX_LEGS; i++) {
\t\tif (conf_legs[i].owner && conf_legs[i].owner != a &&
\t\t    conf_legs[i].rate) {
\t\t\tpeer = &conf_legs[i];
\t\t\tbreak;
\t\t}
\t}
\tif (!peer) {
\t\tmtx_unlock(&conf_lock);
\t\treturn;
\t}
\tsize_t frames = af->sampc / af->ch;
\tint16_t *mic = af->sampv;
\t/* Peer samples consumed for this TX frame at the peer's rate. */
\tsize_t need = (size_t)((uint64_t)frames * peer->rate / af->srate);
\tif (!need)
\t\tneed = 1;
\tfor (size_t i = 0; i < frames; i++) {
\t\tsize_t pos = (size_t)((uint64_t)i * peer->rate / af->srate);
\t\tint32_t p = 0;
\t\tif (pos < peer->count) {
\t\t\tint32_t s0 = peer->ring[(peer->head + pos) %
\t\t\t\t\t\tCONF_RING_CAP];
\t\t\tint32_t s1 = (pos + 1 < peer->count)
\t\t\t\t? peer->ring[(peer->head + pos + 1) %
\t\t\t\t\t\tCONF_RING_CAP]
\t\t\t\t: s0;
\t\t\tuint32_t frac = (uint32_t)(((uint64_t)i *
\t\t\t\tpeer->rate) % af->srate);
\t\t\tp = s0 + (int32_t)((int64_t)(s1 - s0) *
\t\t\t\t(int64_t)frac / (int64_t)af->srate);
\t\t}
\t\tp = (p * 85) / 100; /* peer slightly under local mic */
\t\tfor (uint8_t c = 0; c < af->ch; c++)
\t\t\tmic[i * af->ch + c] =
\t\t\t\tconf_sat((int32_t)mic[i * af->ch + c] + p);
\t}
\tsize_t adv = need < peer->count ? need : peer->count;
\tpeer->head = (peer->head + adv) % CONF_RING_CAP;
\tpeer->count -= adv;
\tmtx_unlock(&conf_lock);
}""",
        "desktop conference mixer")

    replace_once(audio,
"""\tMDT_DBG("audio: destroyed (started=%d)\\n", a->started);""",
"""\tconf_unregister(a);
\tMDT_DBG("audio: destroyed (started=%d)\\n", a->started);""",
        "conference unregister")

    replace_once(audio,
"""\terr = mdt_aurecv_alloc(&a->aur, &a->cfg, AUDIO_SAMPSZ, ptime);
\tif (err)
\t\tgoto out;
\tmdt_aurecv_set_owner(a->aur, a);""",
"""\terr = mdt_aurecv_alloc(&a->aur, &a->cfg, AUDIO_SAMPSZ, ptime);
\tif (err)
\t\tgoto out;
\tmdt_aurecv_set_owner(a->aur, a);
\tconf_register(a);""",
        "conference register")

    replace_once(audio,
"""\t/* Encode and send */
\tencode_rtp_send(a, tx, &af);""",
"""\t/* Local conference: add the other party before encode. */
\tconf_tx_mix(a, &af);

\t/* Encode and send */
\tencode_rtp_send(a, tx, &af);""",
        "conference TX mix")

    bindings = SDK / "bindings/flutter/lib/src/ffi_bindings.dart"
    replace_once(bindings,
"""  late final _medut_audio_use_external = _medut_audio_use_externalPtr
      .asFunction<int Function(bool)>();""",
"""  late final _medut_audio_use_external = _medut_audio_use_externalPtr
      .asFunction<int Function(bool)>();

  /// Device-local two-call conference on the platform audio device.
  int medut_audio_set_conference(bool enable) {
    return _medut_audio_set_conference(enable);
  }

  late final _medut_audio_set_conferencePtr =
      _lookup<ffi.NativeFunction<ffi.Int Function(ffi.Bool)>>(
        'medut_audio_set_conference',
      );
  late final _medut_audio_set_conference = _medut_audio_set_conferencePtr
      .asFunction<int Function(bool)>();""",
        "FFI conference binding")

    messages = SDK / "bindings/flutter/lib/src/messages.g.dart"
    replace_once(messages,
"""  Future<Map<String, Object?>> appOwnedAudioStatus() async {""",
"""  Future<void> setConference(bool enable) async {
    final pigeonVar_channelName = 'dev.flutter.pigeon.medut.MedutHostApi.setConference$pigeonVar_messageChannelSuffix';
    final pigeonVar_channel = BasicMessageChannel<Object?>(
      pigeonVar_channelName,
      pigeonChannelCodec,
      binaryMessenger: pigeonVar_binaryMessenger,
    );
    final Future<Object?> pigeonVar_sendFuture = pigeonVar_channel.send(<Object?>[enable]);
    final pigeonVar_replyList = await pigeonVar_sendFuture as List<Object?>?;

    _extractReplyValueOrThrow(
        pigeonVar_replyList,
        pigeonVar_channelName,
        isNullValid: true,
    )
    ;
  }

  Future<Map<String, Object?>> appOwnedAudioStatus() async {""",
        "host API conference method")

    backend = SDK / "bindings/flutter/lib/src/ffi_backend.dart"
    replace_once(backend,
"""  @override
  Future<Map<String, Object?>> appOwnedAudioStatus() async => const {};""",
"""  @override
  Future<void> setConference(bool enable) async {
    _requireRunning('medut_audio_set_conference');
    _check(_b.medut_audio_set_conference(enable),
        'medut_audio_set_conference');
  }

  @override
  Future<Map<String, Object?>> appOwnedAudioStatus() async => const {};""",
        "FFI backend conference")

    medut_dart = SDK / "bindings/flutter/lib/medut.dart"
    replace_once(medut_dart,
"""  /// Diagnostics for the app-owned engine: armed, running, format, frame""",
"""  /// Device-local two-call conference on the platform audio device:
  /// each remote party hears the local mic plus the other party.
  /// Desktop only; mobile uses the app-owned conference instead.
  Future<void> setConference(bool enable) =>
      _run('setConference', (a) => a.setConference(enable));

  /// Diagnostics for the app-owned engine: armed, running, format, frame""",
        "Dart conference API")

    engine = APP / "lib/desktop/engine.dart"
    replace_once(engine,
"""    _conferencePending = true;
    final heldBefore = pair.where((c) => c.phase == Phase.held).toList();
    try {
      for (final c in heldBefore) {
        await _quiet(() => c.call.resume());
      }""",
"""    _conferencePending = true;
    final heldBefore = pair.where((c) => c.phase == Phase.held).toList();
    try {
      for (final c in heldBefore) {
        await _quiet(() => c.call.resume());
        // Resume has no distinct SDK state event; the leg is active
        // once resume() is accepted (same as _resume does).
        c.phase = Phase.active;
      }""",
        "merge resume phase")

    replace_once(engine,
"""      // Windows WASAPI uses shared-mode capture/render clients: each SIP leg
      // receives the same local microphone and Windows mixes both playbacks.
      localConference = true;""",
"""      // Real cross-audio bridging in the SDK mixer: each remote party
      // hears the local mic plus the other party (mix-minus). Shared
      // WASAPI alone only let the local user hear both.
      try {
        await _sdk?.setConference(true);
      } catch (_) {
        _notice('Audio bridging unavailable in this build; merged parties may not hear each other.');
      }
      localConference = true;""",
        "merge enables SDK mixer")

    replace_once(engine,
"""  Future<void> _unmergeCalls() async {
    if (!localConference && !_conferencePending) return;
    localConference = false;
    _conferencePending = false;""",
"""  Future<void> _unmergeCalls() async {
    if (!localConference && !_conferencePending) return;
    localConference = false;
    _conferencePending = false;
    await _quiet(() async => _sdk?.setConference(false));""",
        "unmerge disables SDK mixer")

    # Any path that clears conference state must also stop the mixer.
    for old, new, label in (
        ("""    if (localConference || _conferencePending) {
      localConference = false;
      _conferencePending = false;
    }
    ac.autoAnswer?.cancel();""",
         """    if (localConference || _conferencePending) {
      localConference = false;
      _conferencePending = false;
      unawaited(_quiet(() async => _sdk?.setConference(false)));
    }
    ac.autoAnswer?.cancel();""", "finish stops mixer"),
        ("""    if (localConference || _conferencePending) {
      localConference = false;
      _conferencePending = false;
    }
    ac.endedLocally = true;""",
         """    if (localConference || _conferencePending) {
      localConference = false;
      _conferencePending = false;
      unawaited(_quiet(() async => _sdk?.setConference(false)));
    }
    ac.endedLocally = true;""", "hangup stops mixer"),
    ):
        replace_once(engine, old, new, label)


def patch_pubspec() -> None:
    replace_once(APP / "pubspec.yaml",
"""  medut:
    git:
      url: https://github.com/Ibrahimgamal99/Medut-SDK.git
      path: bindings/flutter
      ref: b6354b138a56483611723132922edfef8715219b""",
"""  medut:
    path: ../../sdk/Medut-SDK/bindings/flutter""", "local patched SDK dependency")


def main() -> None:
    for path in (
        SDK / "src/audio/external.c",
        SDK / "include/medut.h",
        APP / "android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt",
        APP / "lib/desktop/engine.dart",
    ):
        if not path.exists():
            raise SystemExit(f"Required submodule file missing: {path}")
    patch_sdk()
    patch_android_app()
    patch_desktop_app()
    patch_desktop_mixer()
    patch_pubspec()
    print("Shadow-SIP local 3-way conference patch applied.")


if __name__ == "__main__":
    main()
