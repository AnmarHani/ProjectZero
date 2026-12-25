# How to release a version

**The repository must be public.** From a private one, nobody else could download the images, and GitHub does not make the proof of where they come from. The workflow then stops in its first step, before it builds anything.

1. Choose the number. Repairs raise the last one, features the middle one. The first one is for changes that the owner of a server has to read about.
2. Write it into the files:

   ```sh
   python3 deployments/projectzero/release/version.py 1.2.3
   ```

3. Write what is new under `## 1.2.3` in `CHANGELOG.md`, in words for the people who use it. This becomes the page of the release.
4. Look at `deployments/projectzero/release/stops.json`:
   - `min_from` is the oldest version that can go to this one directly. Raise it only when a change of the database needs one before it. A server that is older is then told to go there first.
   - `major_notes` are the lines that the owner of a server has to read before a new first number.
5. Try it: `deployments/projectzero/test/update.sh` with images you have built.
6. When it is on `main` and all checks are green, put the tag on it:

   ```sh
   git tag v1.2.3 && git push origin v1.2.3
   ```

The workflow "Release" then builds the images for both kinds of processors, installs the release on an empty server, and makes the page at GitHub. It refuses a tag that is not on `main` or does not fit the file `VERSION`. Nothing is released if a step fails: repair it, and run the failed jobs again.

The packages must be public as well. GitHub keeps new ones private, so the first time the workflow stops before the page is made, and names them. Make each of them public under **Packages**, then run the failed job again.

A version that is out is never changed. If something is wrong with it, release the next one.
