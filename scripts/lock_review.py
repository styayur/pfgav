# SPDX-License-Identifier: AGPL-3.0-only
"""Replay the bounded lock updates. No future object is admitted by this table."""
import base64
from collections import Counter
from hashlib import sha256, sha512
import json
import re
import tarfile
import tomllib
import zipfile

from license_audit import digest
from license_scan import git


# The repository and exact replacement commit identify one receipt.
# Store its predecessor, both input digests and the reviewed package digest.
REVIEWS = {
    ("OPin", "a1b82668b17eb7686c932880f3575a89f90afcc0"): (
        "6e6b1b952635cb4fe22755ab15c19c633679e2bb",
        "0d681d406d1ae5c365b1431fb791adb163c5c787a61d866e933b337c6a343a96",
        "c92c0d571440d04d724196da708f409c422ab88b53da13b97f2faa9430938ce2",
        "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
    ),
    ("Caligura", "4ba54f84daeae08843b42c3225c83880d3445173"): (
        "d07ac1b5eb85b583117e0855a576933ca4d43205",
        "611d174aea21b9ea855bdfe3d79b7b0d78825ef67d7cc6cf26677df74304461d",
        "9bff3c68dd65ebadff1ef1c8b92e2f58dcabeb29c10607732d0188d57c1b2b60",
        "4773aef7fb999e005c6f1b9260caf3540792c2e0cefe280879551861549eb66f",
    ),
    ("matsh", "b279de434459b9576339d44c0dfbd96a4bcd86ae"): (
        "d79598d8cced75e58f527e8dbce0c7c4f142dea1",
        "ad3f20e8ff3752aa73b5dc5dd9436d8c59494e8e23c0e6ddde8ecfa740b7e569",
        "d143e3d62789b8d6e10c5077af7edf965208d8f25d83c8d66bbfe1eb46591ce9",
        "6bff25573d0280c9932e7dd9a1f79c5efc8b675042a6460e0dc1fbe0d9d7e049",
    ),
    ("chat-exportable", "d151597bf1a422258d83bcdf7e6ef5ba18ad7eee"): (
        "6b320c34423ebd2db1d0d599296554069bfcaf04",
        "a41fe708c4b8687e9748c716277bc0d5a3c8b062a9b8aed92d6898c6e67d28bf",
        "cb8792be7feadabd88806fc4453bf28d9cd4f809d9620b2b3a204cc892d093bc",
        "dbeeca23bd5c9a31860af99b77669f8775b2bbb6a4a588d7c6f22bb5d159f347",
    ),
    ("publishing-workbench", "128d77f3f4a530050d7bd1c4564e7f6625eaf6e3"): (
        "c1b1019dd97d4a9bc4d3793512e4052c1e5f5dc1",
        "57ebe8369e68353117e384c965be2353ae060a9361ef6306d42f0d18dd51695e",
        "aa1543f4893ff203a4b9a1d32962a77640dee17c55e9549680208e2de8144836",
        "cb58882a541ce40e3ccdb922e3881cf3abf9f86e315581241dfc6e21d4b4f237",
    ),
    ("calligra", "a4abe9488e8f536daaf2146949782fcd560ca65b"): (
        "4476bc1abf283c0f65a2494f8936622cff0730f4",
        "ec803483f31281a2e221edfc7d8ce4deb0bafd92d07e26d90146f56af6365a06",
        "176377ee7815d8be563a92761e2427eb20f50bfb188888ab616e46b87f0427d3",
        "758777dccff9c0e1b8af9a047434b39912ad84263cd9bbd34d752ff0c4d5609f",
    ),
    ("chat-exportable", "4392bee0f36c58b4969d1d089b4a2a0e45e3f08a"): (
        "d151597bf1a422258d83bcdf7e6ef5ba18ad7eee",
        "cb8792be7feadabd88806fc4453bf28d9cd4f809d9620b2b3a204cc892d093bc",
        "3159be49d25b09d3fe4ba591925607739537e3ea5fb314446d209b962f5ab1a3",
        "70f978699b39f551fa042c9a3650bed9b2c0fbd34cbaa122e697a30253825592",
    ),
    ("vextessera", "1fa231698c10bdd7873de88c7a4495f4e27b7668"): (
        "a30335f19e9c460c9dedaf44af4de131fef67453",
        "14c2bd731b12e9b6f9eaea0c4cf08a13f71bf14df3d9cef8057519dd6a79426a",
        "4e7cf418f9099332342ef6f9fcef69b03be38c166bceeba83a791554992c578e",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("ripple", "a87d239a5e1a16f1b7725327b3269e48e7df41e9"): (
        "199f8704dd5229bb5f915cf6a367e3dfad4295a1",
        "f17a6976f7f1104c62aae972ac0aa382b73dd90de18900d41b36d972872c0a35",
        "ebb62c04ca1d16504f274d15161e901d7771f211df8d3d7f815fb2c4fcd6bc4d",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("ogleans", "7bd37d4e3f0def32a2b9eda78c112af50fafea7c"): (
        "6cd078057b0e12e0ee334d3986b0cd8ad701667b",
        "e1053c4c486f6fabd6b81d7a1cf1d5096a663081995b09d8095f23085c209934",
        "0eb80696b4129ce04265459da12d46a2c68bd7d0bff1895bac22be279b813302",
        "70082ffd3882c9e92064a0428008666fbbb29425f85ba168b619542a88d94b0e",
    ),
    ("AnamaAura", "ef123e9b54c1282622dd22029ef70a904ecc8b6f"): (
        "36101a3edbec51cc962926265e1d73cfbffafac1",
        "9c45791060c6be78306d548411d03fc88ba3af899652a09c8ec84d5291e36a3a",
        "60e393d45df0f722e5ef233f752da168edd570e5af5ad637adff2643591f7951",
        "e4b1d32abaa23115a20a428b48a06638bcbcfb8e003b558fd3d28b9154c9abb2",
    ),
    ("wumen", "52c39e2e103522ed9e1077e66ac5e3ade63a262b"): (
        "e1cd90846db8713a690c71f6b428febb17f1fca5",
        "87786977303972339a85fb97a04af68bfe243757f41178919d2fae59e4bc44f2",
        "45f8f05e172d6d348bf93baba756f1a588cdf71180f898bb02868fb55967cf17",
        "40082d2f2621b90e73cae5b3f996e9eccebf386e45b12249d5bd942157c3b806",
    ),
    ("fitimart", "67be133b744dd5bc14dcc2cdaf816c827a297e91"): (
        "f1c195719b40d9ce1c0c9a3841b2f8480011ca40",
        "416565f65ad32debf1ab0c31fcde88e38da142ddbe95184ff1429830fe98cfcb",
        "61ebcddd723553c18219bae1174135d5b1d35224c02c34980c3b728a30cb1f54",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("trucli", "ece966489173ade818471329954858c7acf39061"): (
        "280af867803f586f4629aa4efd3b55be3200a320",
        "d9d59f9f424db71be077854c272c0ef9ac955dc4bd18fa8662ce8e4c77a28f00",
        "d4e02c9e68e1e5810c029b38bbe13cfa3a3485918bdc480c99515b87509fce9f",
        "fc849181d9123163da80113d9324023c6af2f76aaee8f660b0e95c693750360e",
    ),
    ("publishing-workbench", "c61b126c143e9691bd85a19163264714e40d0066"): (
        "128d77f3f4a530050d7bd1c4564e7f6625eaf6e3",
        "aa1543f4893ff203a4b9a1d32962a77640dee17c55e9549680208e2de8144836",
        "59896cf2da21fb34de3e5f522daa8583de3d290d7ed77177294c12be4a77c4c9",
        "3b76ad175631d6ef5a904259fb36be3459e2543f60fdce2b5c8b2d42895e5f5a",
    ),
    ("gitpad-plus", "702ca61db38226df4a3ef8e8bab73fd8ca96e353"): (
        "8881431e3a4ceb19b86b2f01443a03b5f7195387",
        "c0d01bb440006dcdd2e79ad17902433041ab116d86c0f14ca78ef48fe36cf3a2",
        "bd6dcb6ebb6da9b932778e1dc6ecce7122b688ac740f256f4d017c31a705ddc8",
        "8aa792fffc15750408b386f4247c0ec5c2dd1c0f1983f95fa566908279062f2f",
    ),
    ("Ergondesu", "57183ffdf31b3e6913bd298b8b53a06aef777ee0"): (
        "87a1d054bd4862880e33994920a4203bc66639f7",
        "6e2d322f162f6af7cd18f55c8a8a7f00183217c423f36ae1444a83770e7dd9c0",
        "443e3032077b2cc18ce1f1b8b33bd233c730d3e814808fae935354327e897ca0",
        "c9a14a5a125987be3931ba29a528c87779a9dde0b77aa85c7656a41078b97226",
    ),
    ("glyphibe", "5fb15890e41f81128773ea83fe09202d1a139b3d"): (
        "7d652d5923d2453b292849a9f1cfa423ea295801",
        "89d43b5540a8c0d3495e4837a8a738ddba66c277e796fbe47a7fce5b87271ea8",
        "a3c97c955c27851f3292ea39e3f5b9a806ae069cd914a5575612a71afb110c42",
        "0e962577a0e44d451936368fcba9c3cbb53808b5085d549b16020660dd3c22ba",
    ),
    ("OPin", "65c1da82fc039c2baff17749ab4f9dd72d4a109a"): (
        "a1b82668b17eb7686c932880f3575a89f90afcc0",
        "c92c0d571440d04d724196da708f409c422ab88b53da13b97f2faa9430938ce2",
        "739b843114406d08880e3a1930cdde8de5425e63825a01200ad2f2b0704d3f26",
        "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
    ),
    ("Jielliuq", "27e02e5cc165823bfc97414d5ddb4fdf3e5a5ddb"): (
        "bf2d70dd1b8cd8c9b30d8840f3663d290d7ee6c1",
        "53bfe238ccb60c57c728610e99589214e3134c07536b56dddd55a8152523b20b",
        "9ee2620b51e78a9ddd0fa74062abbdc57ba001367b99ea3d374bafc58737afbd",
        "eb53eed0d4938741de38da94b50b5ad3c8605df7bbe5704256a1c69317a262b6",
    ),
    ("matsh", "b8938ca1912c42bad50ce6e230af558e1fcf97df"): (
        "b279de434459b9576339d44c0dfbd96a4bcd86ae",
        "d143e3d62789b8d6e10c5077af7edf965208d8f25d83c8d66bbfe1eb46591ce9",
        "9d39bfb16e0928f616091b5e291f03ef88a48fbd63098fc4528aeab94527f29b",
        "dba8d214f51512d6c1dcc4ed675cc5cf3e57b3cf9607928494361e265111c775",
    ),
    ("Nickspeare", "78820641171f9b4a772b67acaddd03182c5478cd"): (
        "0b6eb8b588fa427607361d3538bd3848e1d66b3e",
        "1ac36b6463ff7cff15b6e92c5d98f7fd6916eb50c9407154ed9a4d6fd82e49e8",
        "035622a27c233912d87c0db68b82413b2da982dbd5285e3a286a5c6703c31d31",
        "12b298df684fe522a215bdb5518be1d98e3aea4f8861c2abf7adf3a3606780b0",
    ),
    ("LGXT-Assistant", "332d17bc755b2ca47129414fa7f16dc36af347e5"): (
        "b69a845011b019a3a6d4f4d883c7c1384d12dd5a",
        "8df9a88f907136eab6752f018fa516fb6f00427a5c339df17ed90c7920843b52",
        "f0d7d7427262a5f0c5729894b7068d86b4e441db43f3e8f652ceda708e88a24c",
        "4c64ccd21df412a635ed52061cfda4cd5d070c1bba0fc2b829977f717ddac33f",
    ),
    ("AnamaAura", "01a8ec38a934cd414a7d1302bd8b1bff522d128d"): (
        "ef123e9b54c1282622dd22029ef70a904ecc8b6f",
        "60e393d45df0f722e5ef233f752da168edd570e5af5ad637adff2643591f7951",
        "e962709723b1a36b632326200ccc49adbdab4903d9f5f3f8838e610f580d5c4c",
        "7350ec13883bbbb7c387599f9ecbcc49c3f23ba38cd7fe3fa0e05ecc8b6d95f0",
    ),
    ("V2Wpro", "27bc2b05be037c080b7af819d9d7372ed6c5e00e"): (
        "1b8a61777cb0303027787ca4971aeededda2ca27",
        "e1682b62b5eb6a08d2186c5af8e3ae71c36cc71b9b80b83feaa5b4a83873f49b",
        "05fe41aaff4bc293198187114a0e58deef1f51701542dd0953bd9b1f4131c299",
        "f2de775cc396c64ff27199b1efd35575cb2ac82005738f55fa5525b924266f61",
    ),
    ("compoto", "b34234749c7e13d556a3e3fd6cdee9fe908f8e33"): (
        "d4d5829182d0b3a5d3147dcc4509940ab6056022",
        "357e3c3f3158b7dff81437e8fe0868ba8a615f43e615d25f4754d968f69ab44a",
        "a60d1c8c1b9d0f0fa97017afc4a8c5a5d7e14ce022ca4338bc57d573fb021698",
        "e1c5f71f4a93df52b3e8896e408ed6a9eb0dbed4293bcf1bc3c57db8800f7afe",
    ),
    ("mzk", "919c9ba79abf6674b00ed40d9eb94f4b2f5f0b53"): (
        "6cc0527d56744e8f3c13c88d9b0bf2e5cca0cba2",
        "4103b0cc2198873aa16c5166944f883f39c9f9818a3b7f3e81204c8abbaaf0b3",
        "c6e65c871e228c15f0e877d20815904f1d5d0f62dc5f28fa45235569cdf6cdf5",
        "2a99a9f37b448a4c9b7d76dd866a3bb5f9550711cbda51fbf27fe80a79224538",
    ),
    ("fitimart", "43974aa3c37de736940d1ed8bb8bb7550186be37"): (
        "67be133b744dd5bc14dcc2cdaf816c827a297e91",
        "61ebcddd723553c18219bae1174135d5b1d35224c02c34980c3b728a30cb1f54",
        "683d3d02fd17c619f08921070d223e52d722afe97e0a1eea57d0f1b63bb4c310",
        "d0a8f4ae5dca36e9287db024b9ceaef46d2b051941e1e5fc8dd274c9b970dd9f",
    ),
    ("petite-grace", "58d5fe025bb4c99e304f249e18db5b7869b1e72e"): (
        "34cf14aa1344d55bd56161dd64948be563b1c54d",
        "2dea3c77b69b38c2d936704627b80c40100aa165c4cc852c0de5e66b634c04d1",
        "96f4e73aa76d51b4a3bb7b3c162281d15ae170e0896c5c4ed7a607ee451dfcfb",
        "063f41c5f577d2e426cd13ce59eefe88e48705a719c3123d6a665acde95a1bee",
    ),
    ("ripple", "8649c610358fd4bf3e12aea9425f2036fcd0c1d8"): (
        "a87d239a5e1a16f1b7725327b3269e48e7df41e9",
        "ebb62c04ca1d16504f274d15161e901d7771f211df8d3d7f815fb2c4fcd6bc4d",
        "b3cfc5aefdf1c78100a2f6da5c8c4204b5e6bece7d560dea1dfee3316e50e64b",
        "0b57ae859aa78dc4ae6f27056f73fb2d2fd74f3bfc1c5ef2abf5b94c14a5799f",
    ),
    ("publishing-workbench", "cc853b61127527381d774c12ed9322af2489fedf"): (
        "c61b126c143e9691bd85a19163264714e40d0066",
        "59896cf2da21fb34de3e5f522daa8583de3d290d7ed77177294c12be4a77c4c9",
        "49e10c694f347228e25f5460c007dc1f4390b4a8d6d74dff9ab70aff433733bd",
        "6864e44903c8a9faf65448b6e44e85fd6268fbd067712d5fc7077afdf6c6ac7b",
    ),
    ("gitpad-plus", "8139516ef5e115e896f57a395b0f08bd45b8fb77"): (
        "702ca61db38226df4a3ef8e8bab73fd8ca96e353",
        "bd6dcb6ebb6da9b932778e1dc6ecce7122b688ac740f256f4d017c31a705ddc8",
        "59148ef91c11d0c5701fc28f03dc6dafe878d6ef598bea0b1512b195fa500ae6",
        "e6a7b873971250ced97c0e0638d25f2cbaf0b0fd43cbb407c8da9d5010b58eb7",
    ),
    ("ogleans", "7719d81970dce0bd3ae81a471d197299fc8e160f"): (
        "7bd37d4e3f0def32a2b9eda78c112af50fafea7c",
        "0eb80696b4129ce04265459da12d46a2c68bd7d0bff1895bac22be279b813302",
        "603858d29427c8013653eb9feee83e2195997322bbd4b4fa7f0c23b13254109e",
        "1d5b668fcf2227e1b1ca096ae3ace04d28d4c71da9f40915a0ffb6ecdb539b4f",
    ),
    ("calligra", "03648f21a8f7d8ce1eb5124b959ee40e379d1298"): (
        "a4abe9488e8f536daaf2146949782fcd560ca65b",
        "176377ee7815d8be563a92761e2427eb20f50bfb188888ab616e46b87f0427d3",
        "b03bebea7e79de830f8e314e86950a7a4ca78a79d1ffabb6881402f2c84ed91f",
        "ec2fc1b500e772fb7f6f3db0d6a43e9b02d3748a40e0b702b8b62c815bbe386e",
    ),
    ("compoto", "7e0995f6173d6cb5b2bc3551494faebcc57e1ca5"): (
        "b34234749c7e13d556a3e3fd6cdee9fe908f8e33",
        "a60d1c8c1b9d0f0fa97017afc4a8c5a5d7e14ce022ca4338bc57d573fb021698",
        "d38e517bb4a102e0e813d1e67e0e8acec73f1d716d590be97ce8c247b54430c3",
        "3351558c3428313c15762b498b9bc2a9e397a836ca2cc2784643211303600f72",
    ),
}


def require(value):
    if not value:
        raise ValueError("unverified lock revision")


def matches(name, before, after):
    pin = REVIEWS.get((name, after["head"]))
    return bool(pin and (before["head"], digest(before), digest(after)) == pin[:3])


def validate(change, before, after, review):
    name = change["repository"]
    if review.get("resolutionReview") is True:
        return validate_resolutions(change, before, after, review)
    entries = review["packages"]
    subjects = entries
    pnpm = review.get("pnpm")
    if pnpm is not None:
        subjects = dict(packages=entries, pnpm=pnpm)
    if name == "calligra":
        subjects = dict(packages=entries, runtime=review.get("runtime"))
    require(matches(name, before, after) and digest(subjects) == REVIEWS[name, after["head"]][3])
    if name == "OPin":
        require(not entries and len(change["added"]) == len(change["removed"]) == 1)
        require(all(change[k][0][:2] == ["uv.lock", "opportunity-index"] for k in ("added", "removed")))
        return
    require(entries)
    allowed = {"package-lock.json", "tests/fixture/package-lock.json", "apps/web/package-lock.json"}
    if pnpm is not None:
        # The general scan records lock objects, not a resolved pnpm component inventory.
        path = pnpm["lock"]
        require(path in {"pnpm-lock.yaml", "apps/desktop/pnpm-lock.yaml"})
        require(path in before["limitations"] and path in after["limitations"])
        require(change["changed"] == ["locks"] and not change["added"] and not change["removed"])
        require(before["locks"][path] != after["locks"][path] and all(p["use"] == "build" for p in entries))
        require(len({p["name"] for p in entries}) == len(entries))
        allowed = {path}
    else:
        require(Counter(tuple(r[:3]) for r in change["added"]) ==
                Counter((p["lock"], p["name"], p["version"]) for p in entries))
        if name in {"AnamaAura", "glyphibe"}:
            allowed.add("apps/desktop/package-lock.json")
        if name == "glyphibe":
            allowed.add("apps/extension/package-lock.json")
    for p in entries:
        package, version = p["name"], p["version"]
        require(re.fullmatch(r"(?:@[a-z0-9_-]+/)?[a-z0-9_.-]+", package))
        require(re.fullmatch(r"\d+\.\d+\.\d+", version))
        require(p["lock"] in allowed)
        require(p["source"] == f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{version}.tgz")
        require(p["compatible"] is True and p["attribution"].strip() and p["notices"])
        require(p["selected"] in p["declared"].split(" OR ") and p["use"] in {"build", "browser", "fixture"})
        require(all(re.fullmatch("[0-9a-f]{64}", h) for h in [p["sha256"], *p["notices"].values()]))
        require(re.fullmatch("sha512-[a-zA-Z0-9+/]{86}==", p["integrity"]))


def inspect(path, p):
    require(path.stat().st_size <= 120_000_000)
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == p["sha256"])
    require("sha512-" + base64.b64encode(sha512(raw).digest()).decode() == p["integrity"])
    root = "three" if p["name"] == "@types/three" else "package"
    with tarfile.open(path, "r:gz") as archive:
        seen = set()
        metadata = None
        notices = {}
        for entry in archive:
            require(entry.name not in seen and len(seen) < 25_000)
            seen.add(entry.name)
            if not entry.name.startswith(root + "/"):
                continue
            key = entry.name[len(root)+1:]
            if key == "package.json" or re.fullmatch(r"(?i)(?:licen[cs]e|copying|notice|copyright|unlicense)[^/]*", key):
                require(entry.isfile() and 0 < entry.size <= 8_000_000)
                body = archive.extractfile(entry).read()
                if key == "package.json":
                    metadata = json.loads(body)
                else:
                    notices[key] = sha256(body).hexdigest()
        require(metadata and [metadata[k] for k in ("name", "version", "license")] ==
                [p["name"], p["version"], p["declared"]])
        if p.get("noticeFrom"):
            require(not notices and p["name"].startswith("@biomejs/cli-") and p["use"] == "build")
        else:
            require(notices == p["notices"])
        return metadata


def verify_pnpm(repo, before, after, review, folder, read):
    """Verify each document, exact workspace objects and every new registry resolution."""
    import yaml

    pins = review["pnpm"]
    path = pins["lock"]
    workspace = path.removesuffix("pnpm-lock.yaml") + "pnpm-workspace.yaml"
    documents = []
    for revision, key in ((before, "workspaceBefore"), (after, "workspaceAfter")):
        obj = revision["head"] + ":" + workspace
        require(git(repo, "rev-parse", obj).decode().strip() == pins[key])
        docs = list(yaml.safe_load_all(read(revision, path)))
        require(len(docs) == pins["documents"] and len(docs) in {1, 2})
        documents.append(docs)
    old, new = documents
    require(old[:-1] == new[:-1])
    prior, target = old[-1], new[-1]
    require(prior["lockfileVersion"] == target["lockfileVersion"] == "9.0")
    require(prior["importers"] == target["importers"])
    old_packages, packages = prior["packages"], target["packages"]
    require(all(packages[k] == old_packages[k] for k in packages.keys() & old_packages.keys()))
    entries = {p["name"] + "@" + p["version"]: p for p in review["packages"]}
    require(entries.keys() == packages.keys() - old_packages.keys())
    for key, package in entries.items():
        require(packages[key]["resolution"] == {"integrity": package["integrity"]})
        require(key in target["snapshots"])
        filename = package["name"].replace("/", "+") + "-" + package["version"] + ".tgz"
        inspect(folder / filename, package)


def verify(repo, before, after, review, folder):
    """Reopen exact lock and package objects. Never install, extract or run archive code."""
    validate(review["change"], before, after, review)

    def read(snapshot, path):
        obj = snapshot["head"] + ":" + path
        require(git(repo, "rev-parse", obj).decode().strip() == snapshot["locks"][path])
        return git(repo, "show", obj)

    if review.get("resolutionReview") is True:
        return verify_resolutions(repo, before, after, review, folder, read)
    if review["change"]["repository"] == "OPin":
        locks = []
        for snapshot in (before, after):
            lock = tomllib.loads(read(snapshot, "uv.lock").decode())
            manifest = tomllib.loads(read(snapshot, "pyproject.toml").decode())["project"]
            project, = (p for p in lock["package"] if p["name"] == manifest["name"])
            require(project["source"] == {"editable": "."} and manifest["name"] == "opportunity-index")
            require(project.pop("version") == manifest.pop("version"))
            locks.append((lock, manifest))
        require(locks[0] == locks[1])
        return

    require(folder is not None)
    if "pnpm" in review:
        return verify_pnpm(repo, before, after, review, folder, read)
    if review["change"]["repository"] == "calligra":
        deps = tomllib.loads(read(after, "apps/api/pyproject.toml").decode())["project"]["dependencies"]
        lines = read(after, "apps/api/requirements.txt").decode().splitlines()
        for item in review["runtime"]:
            spec = item["name"] + "==" + item["version"]
            require(spec in deps and spec in lines)
            path = folder / item["filename"]
            require(path.stat().st_size <= 80_000_000 and sha256(path.read_bytes()).hexdigest() == item["sha256"])
            if path.suffix == ".whl":
                with zipfile.ZipFile(path) as wheel:
                    for filename, pin in item["notices"].items():
                        require(wheel.getinfo(filename).file_size <= 8_000_000)
                        require(sha256(wheel.read(filename)).hexdigest() == pin)
            else:
                with tarfile.open(path, "r:gz") as archive:
                    for filename, pin in item["notices"].items():
                        member = archive.getmember(filename)
                        require(member.isfile() and member.size <= 8_000_000)
                        require(sha256(archive.extractfile(member).read()).hexdigest() == pin)
    # Separate desktop and extension locks can contain the same package.
    packages = {(p["lock"], p["name"], p["version"]): p for p in review["packages"]}
    manifests = {}
    for path in sorted({p["lock"] for p in packages.values()}):
        lock = json.loads(read(after, path))
        require(lock["lockfileVersion"] == 3)
        current = lock["packages"]
        root = json.loads(read(after, path.removesuffix("-lock.json") + ".json"))
        for field in ("name", "version", "dependencies", "devDependencies", "license"):
            require(root.get(field) == current[""].get(field))
        old = json.loads(read(before, path))["packages"] if path in before["locks"] else {}
        for key in old.keys() & current.keys():
            if key and old[key].get("integrity") and old[key].get("version") == current[key].get("version"):
                require(old[key]["integrity"] == current[key].get("integrity"))
        for p in packages.values():
            if p["lock"] != path:
                continue
            key = "node_modules/" + p["name"]
            candidates = [v for k, v in current.items() if (k == key or k.endswith("/" + key))
                          and v.get("version") == p["version"]]
            require(candidates)
            for v in candidates:
                require((v["resolved"], v["integrity"], v["license"]) == (p["source"], p["integrity"], p["declared"]))
                require(bool(v.get("dev")) == (p["use"] == "build"))
            filename = p["name"].replace("/", "+") + "-" + p["version"] + ".tgz"
            manifests[path, p["name"], p["version"]] = inspect(folder / filename, p)
    for key, p in packages.items():
        if p.get("noticeFrom"):
            parent = p["lock"], p["noticeFrom"], p["version"]
            require(p["noticeFrom"] == "@biomejs/biome" and packages[parent]["notices"] == p["notices"])
            require(manifests[parent]["optionalDependencies"][p["name"]] == p["version"])
            require(manifests[parent]["repository"] == manifests[key]["repository"])


def validate_resolutions(change, before, after, review):
    """A reviewed replacement is bound to the full decision, including every lock and source."""
    pin = REVIEWS[change["repository"], after["head"]]
    require(matches(change["repository"], before, after) and digest(review) == pin[3])
    require(review["decision"] == "ACCEPT_INPUTS_ONLY" and not after.get("scopeErrors"))
    expected = Counter(tuple(r[:3]) for r in change["added"])
    entries = review["packages"]
    actual = Counter((p["lock"], p["name"], p["version"]) for p in entries
                     if p["lock"] != "pnpm-lock.yaml")
    require(expected == actual)
    for p in entries + review["supplements"]:
        require(p["declared"] and p["use"] and p["notices"])
        require(all(re.fullmatch(r"[0-9a-f]{64}", h)
                    for h in [p["sha256"], *p["notices"].values()]))
        require(re.fullmatch(r"[a-zA-Z0-9_@.+-]+", p["file"]))
    require(review["packages"] or review["supplements"])


def verify_resolutions(repo, before, after, review, folder, read):
    """Reopen both Git inputs and the pinned package bytes. No installers or build scripts."""
    import yaml

    require(folder is not None)
    entries = review["packages"]
    for revision in (before, after):
        for path, oid in revision["locks"].items():
            require(git(repo, "rev-parse", revision["head"] + ":" + path).decode().strip() == oid)

    for path in {p["lock"] for p in entries}:
        items = {(p["name"], p["version"]): p for p in entries if p["lock"] == path}
        require(len(items) == sum(p["lock"] == path for p in entries))
        old, new = (read(rev, path) for rev in (before, after))
        if path.endswith("Cargo.lock"):
            def crates(raw):
                packages = {}
                for package in tomllib.loads(raw.decode())["package"]:
                    if "source" not in package:
                        continue
                    require(package["source"] == "registry+https://github.com/rust-lang/crates.io-index")
                    key = package["name"], package["version"]
                    require(key not in packages)
                    packages[key] = package["checksum"]
                return packages
            prev, curr = crates(old), crates(new)
            require(items.keys() == curr.keys() - prev.keys())
            require(all(curr[k] == prev[k] for k in curr.keys() & prev.keys()))
            require(all(curr[k] == p["sha256"] for k, p in items.items()))
        elif path == "pnpm-lock.yaml":
            documents = [list(yaml.safe_load_all(raw)) for raw in (old, new)]
            require(len(documents[0]) == len(documents[1]) and documents[0][:-1] == documents[1][:-1])
            prev, curr = (doc[-1]["packages"] for doc in documents)
            require(all(curr[k] == prev[k] for k in curr.keys() & prev.keys()))
            pins = {n + "@" + v: p for (n, v), p in items.items()}
            require(pins.keys() == curr.keys() - prev.keys())
            for key, entry in pins.items():
                require(curr[key]["resolution"] == {"integrity": entry["integrity"]})
                require(any(k.split("(", 1)[0] == key for k in documents[1][-1]["snapshots"]))
        else:
            require(path.endswith("package-lock.json"))
            prev, curr = (json.loads(raw)["packages"] for raw in (old, new))
            manifest = json.loads(read(after, path.removesuffix("-lock.json") + ".json"))
            for field in ("name", "version", "dependencies", "devDependencies", "license"):
                require(manifest.get(field) == curr[""].get(field))
            for key in curr.keys() & prev.keys():
                if key and curr[key].get("version") == prev[key].get("version"):
                    require(prev[key].get("integrity") == curr[key].get("integrity"))
            for (name, version), entry in items.items():
                matches = [p for key, p in curr.items() if key.split("node_modules/")[-1] == name
                           and p.get("version") == version]
                require(matches)
                for p in matches:
                    require((p["integrity"], p["resolved"], p["license"]) ==
                            (entry["integrity"], entry["source"], entry["declared"]))
    for p in entries + review["supplements"]:
        if p["source"].startswith("file:"):
            data = git(repo, "show", after["head"] + ":" + p["source"][5:])
        else:
            filename = folder / p["file"]
            require(filename.stat().st_size <= 120_000_000)
            data = filename.read_bytes()
        require(sha256(data).hexdigest() == p["sha256"])
        if p["file"].endswith(".tgz") and p.get("integrity"):
            require("sha512-" + base64.b64encode(sha512(data).digest()).decode() == p["integrity"])
        # The reviewed hashes bind complete archives. Re-read all recorded license files too.
        for name, pin in p["notices"].items():
            if name.startswith("supplement/"):
                require(sha256((folder / name.split("/")[1]).read_bytes()).hexdigest() == pin)
        verify_archive(data, p)


def verify_archive(data, p):
    import io

    files = {k: v for k, v in p["notices"].items() if not k.startswith("supplement/")}
    if p["file"].endswith(".whl"):
        with zipfile.ZipFile(io.BytesIO(data)) as wheel:
            for filename, pin in files.items():
                require(wheel.getinfo(filename).file_size <= 8_000_000)
                require(sha256(wheel.read(filename)).hexdigest() == pin)
        return
    with tarfile.open(mode="r:gz", fileobj=io.BytesIO(data)) as archive:
        # Read regular files as data. Never extract archive paths to the filesystem.
        def member(key):
            entry = archive.getmember(root + "/" + key)
            require(entry.isfile() and 0 < entry.size <= 8_000_000)
            return archive.extractfile(entry).read()
        if p["file"].endswith(".crate"):
            root = p["name"] + "-" + p["version"]
            manifest = tomllib.loads(member("Cargo.toml").decode())["package"]
        else:
            root = p["root"]
            manifest = json.loads(member("package.json"))
        require(all(manifest[k] == p[k] for k in ("name", "version")))
        require(manifest["license"] == p["declared"])
        for filename, pin in files.items():
            require(sha256(member(filename)).hexdigest() == pin)
