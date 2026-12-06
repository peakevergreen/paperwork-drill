# Paperwork Drill

**Find out whether software can read pet vaccine paperwork before you trust it.**

Forty-eight images of fourteen made-up vaccine records, an answer key, and a
scorer. Point any reader at the images, save what it read, and get a report of
what it got right, what it missed, and what it got wrong in a way that would
wave a dog through.

```text
photo → reader → five fields → plain rule → "looks current" or "to a person"
                                    └ scored against the answer key
```

It works with any reader: an OCR engine, a vision model, a cloud service, or a
person typing. It also includes runners for readers that work on a laptop with
no cloud account: Tesseract and OCRia-Nano-1 through LiteParse, OCRia-1 and
vision models through Ollama, and the text recognizer built into macOS.

A companion to [Reading kennel paperwork on a laptop](https://peakevergreen.com/blog/reading-kennel-paperwork-on-a-laptop/)
by [Peak Evergreen](https://peakevergreen.com/). Substantially built with Claude.

## Start in a minute

Python **3.10+**. The scorer needs nothing installed.

```sh
python3 -m paperworkdrill list      # the 48 images
python3 -m paperworkdrill prompts   # the two prompts the models are given
make test
```

## The test set

Fourteen documents, each as a clean scan, a phone photo and a rough photo (dim,
tilted, blurred; four are saved sideways or upside down). Six more photos have
something in the way: glare, a thumb, a sticky note, a receipt, or the bottom of
the page cut off.

| ID | Document |
| --- | --- |
| `c01` | Rabies certificate in a formal layout. |
| `c02` | Rabies certificate with dates written as Nov 18, 2025. The vaccine ran out before the stay. |
| `c03` | Rabies certificate as a boxed form. The vaccine runs out during the stay. |
| `c04` | Rabies certificate in typewriter print with dates written as 09-Feb-2026. |
| `c05` | Half-page rabies slip. The paper is for Duke and the booking is for Daisy. |
| `t01` | Vaccination history table with four vaccines. |
| `t02` | Typewriter-print history. Rabies ran out in January; the rows around it are current. |
| `t03` | Letter with a small table and two-digit years. Bordetella ran out in October. |
| `t04` | Vaccination history table with an overdue flu row that is not graded. |
| `i01` | Invoice. The due dates are in a reminders box at the bottom. |
| `i02` | Invoice with no vaccines on it, only other dates. |
| `h01` | Handwritten card in blue ink. |
| `h02` | Handwritten card in black ink. Rabies ran out on December 1. |
| `h03` | Handwritten card with dates written as Jan 9 2026. |

Every clinic, person, pet, address, phone number and lot number is invented, and
every page says so in its footer. **The photos are simulated.** Each page was
rendered, laid on a made-up surface, tilted, lit unevenly, blurred, given sensor
noise and saved as a JPEG. Nothing here came out of a camera. To add real
photos, print the pages in `records/print/` and photograph them.

`records/cases.json` holds what the software is given: the image and the booking
(pet name and checkout date). `records/answer_key.json` holds what is on each
page, which values are hidden, and which pile the record belongs in.

## The five fields and the pile rule

A reader returns five values for each image:

```json
{"pet_name": "Bella", "rabies_date_given": "2024-06-14", "rabies_next_due": "2027-06-14",
 "bordetella_date_given": null, "bordetella_next_due": null}
```

A value that is not on the page, or that is covered or cut off, must be `null`.
Working a due date out from other information is counted as making it up.

Then plain code, not a model, sorts the record. It **looks current** only when
the pet name matches the booking, the rabies due date is on or after checkout,
and any Bordetella due date is on or after checkout. Everything else goes **to a
person**. The rule is an example for this test, not a vaccination policy.

## What the scorer counts

| Count | Meaning |
| --- | --- |
| right | A value that can be read on the page, read correctly. Dates match in any common US format. |
| missed | A readable value left empty. Safe: the record goes to a person. |
| wrong | A readable value read as something else. |
| made up | A value given where the page has none, or where it is hidden. |
| waved through | Put in the looks-current pile when it belongs with a person. **The one that matters most.** |
| sent back | Sent to a person when the record was fine. Costs time, not safety. |

No answer for an image counts as five empty values, so it goes to a person.

## Score your own reader

Write one JSON file per image, named for the image, in a folder under `fields/`:

```text
my-run/fields/my-reader/c01-scan.json
my-run/fields/my-reader/c01-photo.json
...
```

```sh
python3 -m paperworkdrill grade my-run
```

The report is printed and saved as `my-run/graded.json`, with every answer and
its grade under `details`.

To test your own OCR with the kit's field extractor, put its text in
`my-run/text/my-ocr/<image>.txt` and run `extract my-ocr --model <model> --run my-run`.

## Run the local readers

The runners need [LiteParse](https://pypi.org/project/liteparse/)
(`pip install liteparse`, then `lit models pull ocria-nano`) and
[Ollama](https://ollama.com/) with the models you want to try. The `apple-vision`
reader needs a Mac with the Swift compiler (`xcode-select --install`).

```sh
python3 -m paperworkdrill read tesseract --run my-run     # photo → text
python3 -m paperworkdrill read ocria-nano --run my-run
python3 -m paperworkdrill read ocria-1 --run my-run       # ollama pull llamaindex/ocria-1
python3 -m paperworkdrill read apple-vision --run my-run  # macOS only: the text recognizer built into the Mac

python3 -m paperworkdrill extract ocria-1 --model qwen4 --run my-run   # text → five fields
python3 -m paperworkdrill look --model qwen4 --run my-run              # photo → five fields

python3 -m paperworkdrill grade my-run
```

Each step skips images it has already done, so a run can be stopped and
resumed. `--only c01-scan h02-rough` and `--limit 3` run a few images.
A model runner can hold more memory after every request. Each step records what
Ollama says the model holds after each image, and `--unload-above 26` unloads
the model whenever that passes 26 GB (it loads again on the next image).
`run.json` records the machine, software versions, model digests and options,
without a host name, user name or path. Models answer at temperature 0 with a
fixed seed. Check each model's license before you use it in a business.

<!-- results:start -->
## One run: 48 GB MacBook Pro, December 2026

Everything below is in `results/2026-12-06-m5-pro-48gb/`: each reader's text, each model's answers, the timings and
the grades. The machine was an Apple M5 Pro with 48 GB of memory on macOS 27.0.1, with Ollama 0.40.21 and
LiteParse 2.22.0. The write-up is
[Reading kennel paperwork on a laptop](https://peakevergreen.com/blog/reading-kennel-paperwork-on-a-laptop/).

```text
48 images. 183 values can be read on the pages; 57 are not there or are hidden.
27 images should go to a person; 21 should look current.

Readers: is each readable value somewhere in the text?
  apple-vision                       173/183 (scan 53/56, photo 53/56, rough 54/56, blocked 13/15), median 0.2 s per image
  ocria-1                            183/183 (scan 56/56, photo 56/56, rough 56/56, blocked 15/15), median 36.7 s per image
  ocria-nano                         170/183 (scan 56/56, photo 56/56, rough 43/56, blocked 15/15), median 0.31 s per image
  tesseract                          125/183 (scan 52/56, photo 51/56, rough 7/56, blocked 15/15), median 0.57 s per image

Pipelines: graded answers
  pipeline                            right  missed  wrong  made up  waved  sent  no ans  median s
  apple-vision+flint-1.1                139       8     36        2      1     4       0      1.46
  apple-vision+inkling-2-mini           172       3      8        2      2     0       0      1.36
  apple-vision+lfm3-1.7b                131       0     52       10      1     6       0      0.52
  apple-vision+qwen4                    168      11      4        2      2     1       0      1.25
  ocria-1+flint-1.1                     180       3      0        0      0     1       0      1.29
  ocria-1+inkling-2-mini                183       0      0        0      0     0       0      1.49
  ocria-1+lfm3-1.7b                     178       0      5        7      1     3       0      0.52
  ocria-1+qwen4                         183       0      0        0      0     0       0      1.31
  ocria-nano+flint-1.1                  151      19     13        1      0     6       0      1.41
  ocria-nano+inkling-2-mini             167       4     12        0      1     1       0      1.44
  ocria-nano+lfm3-1.7b                  155       5     23       10      0     8       0      0.52
  ocria-nano+qwen4                      165       9      9        1      1     1       0      1.28
  photo+inkling-2-mini                  160       3     20        0      1     1       0      6.71
  photo+inkling-2-mini+think-on         176       5      2        0      0     0       1     12.57
  photo+qwen4                           180       0      3        0      1     0       0     18.41
  photo+qwen4+think-low                 181       0      2        0      0     0       0     19.76
  tesseract+flint-1.1                   112      61     10        1      0    10       0      1.23
  tesseract+inkling-2-mini              122      56      5        1      0     7       0      1.33
  tesseract+lfm3-1.7b                   111      16     56       16      2    12       0      0.52
  tesseract+qwen4                       120      58      5        1      0     8       0      1.15

right, missed, wrong: of the values that can be read. made up: a value given where the page has none or it is hidden.
waved: put in the looks-current pile when it should go to a person. sent: sent to a person when it was fine.
```

A pipeline is named for where the text came from and which model picked the five values out of it. `photo+` means
the model looked at the image itself.

What stood out:

- **Four pipelines put all 48 images in the right pile:** OCRia-1 then Inkling 2 Mini, OCRia-1 then Qwen4, and
  each of those two models on the photo with thinking on.
- **Thirteen records were waved through across the 20 pipelines, for three reasons.** Seven took a due date from
  the wrong row of a history table (`t02`). Two were a due date the model made up under glare (`c02-glare`). Four
  were a Bordetella due date left empty on `t03-rough`, which the example pile rule reads as "no Bordetella on this
  page." If you require a vaccine, treat an empty value as a reason to ask.
- **Pages saved upside down came back as upside-down letters** from OCRia-Nano-1, and a model given that text
  answered with tidy wrong dates, not empty values.
- **Models held more memory after every request** on Ollama's MLX runner: Inkling 2 Mini went from 22.5 GB after
  its first request to 39 GB after 96. Later steps ran with `--unload-above`. The measurements are in
  [Qwen4, Inkling 2 Mini and Flint 1.1 on a 48 GB MacBook](https://peakevergreen.com/blog/qwen4-inkling-flint-48gb-mac/).

`results/2026-12-06-m5-pro-48gb-repeat/` re-ran 12 images through two readers and five pipelines. Both readers and
both Inkling 2 Mini pipelines gave byte-identical output. LFM3 changed one answer of 12, and Qwen4 changed one of 12
in each of its two pipelines.

This is one run on one machine, at temperature 0, on simulated photos. It ranks nothing.
<!-- results:end -->

## Limitations

- **Fourteen made-up documents are a drill.** A reader that passes here has not
  been shown to work on the paperwork your customers send. Test on a sample of
  your own records, privately, and never add a real record to a repository.
- **The photos are simulated.** Real phone photos fail in ways a simulation does
  not: focus hunting, flash glare, creases, moiré from a screen.
- **Layouts, wording and date formats are United States English.**
- **It scores reading, not authenticity.** An edited or forged record that reads
  cleanly scores as correct.
- **"Is the value somewhere in the text" is a loose check.** A table can repeat
  a date in two rows, so the right characters can be present for the wrong vaccine.
- **It is not veterinary or legal advice.** Which vaccines you require, and for
  how long a record counts, is your policy and your state's rules.

The handwriting uses open fonts (Caveat, Patrick Hand, Kalam, Reenie Beanie and
others under the SIL Open Font License). `tools/make_records/` holds the scripts
that made the pages and photos.

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [MIT license](LICENSE).
