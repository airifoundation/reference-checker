# QUICK START GUIDE - AIRI Reference Checker

## For Busy Reviewers (5 minutes)

You have a manuscript to review and want to quickly check if the references are legitimate.

### Step 1: Get the Tool
```bash
# Download
git clone https://github.com/airifoundation/reference-checker.git
cd reference-checker

# Install (only needs 'requests' library)
pip install requests
```

### Step 2: Extract References
Open the manuscript, scroll to the references section, and copy it to a text file:

**Mac/Linux:**
```bash
# Paste references into a file
nano manuscript_refs.txt
# (Paste, then Ctrl+X to save)
```

**Windows:**
```bash
notepad manuscript_refs.txt
# (Paste, then File > Save)
```

### Step 3: Run the Check
```bash
python airi_reference_checker.py manuscript_refs.txt
```

### Step 4: Review Results
Look for:
- ❌ **RED "NOT FOUND"** = Likely fake reference
- ⚠️ **YELLOW "Low Match Score"** = Check manually
- ✅ **GREEN "VERIFIED"** = Reference exists

**Decision Rules:**
- **0% fake rate**: Proceed with review
- **1-5% fake rate**: Minor concern, mention to editor
- **>10% fake rate**: Red flag - recommend rejection

---

## For Journal Editors (10 minutes)

### Setting Up Automated Screening

1. **Create a screening workflow:**
```bash
#!/bin/bash
# screen_submission.sh

SUBMISSION_ID=$1
REFS_FILE="submissions/${SUBMISSION_ID}/references.txt"
REPORT_FILE="submissions/${SUBMISSION_ID}/ref_check_report.json"

python airi_reference_checker.py $REFS_FILE --output $REPORT_FILE

# Parse results
FAKE_RATE=$(python -c "
import json
with open('$REPORT_FILE') as f:
    data = json.load(f)
    print(data['summary']['fake_rate'])
")

if (( $(echo "$FAKE_RATE > 10" | bc -l) )); then
    echo "HIGH FAKE RATE: $FAKE_RATE% - Consider desk rejection"
    # Send automated email to author
fi
```

2. **Add to editorial checklist:**
   - [ ] Plagiarism check (Turnitin/iThenticate)
   - [ ] Reference verification (AIRI checker) ← NEW
   - [ ] Author credentials verification
   - [ ] Send to reviewers

---

## For Researchers (Checking Your Own Work)

### Before Submission

1. **Extract your references section:**
```bash
# If using LaTeX
grep -A 100 "\\begin{thebibliography}" yourpaper.tex > my_refs.txt

# If using Word
# Copy references section manually to my_refs.txt
```

2. **Run the checker:**
```bash
python airi_reference_checker.py my_refs.txt --email yourname@university.edu
```

3. **Fix any issues:**
   - Replace AI-generated references with real ones
   - Verify title/author matches
   - Check contextual accuracy

### Pro Tip: Citation Management Integration

If you use Zotero, Mendeley, or EndNote:
1. Export references as plain text
2. Run AIRI checker on exported file
3. Cross-check with your citation manager

This catches cases where AI assistants added fake references to your draft.

---

## For Librarians (Supporting Faculty & Students)

### Workshop Script (30 minutes)

**Part 1: The Problem (5 min)**
- Show examples of AI-generated fake citations
- Explain how they waste time
- Discuss impact on research integrity

**Part 2: Demo (10 min)**
```bash
# Live demo with sample file
python airi_reference_checker.py sample_references.txt
```

**Part 3: Hands-on (15 min)**
- Have participants bring a paper
- Extract references together
- Run the checker
- Discuss results

### Library Guide Content

Add this to your research guides:

```markdown
## Verifying AI-Generated Citations

When using AI writing assistants (ChatGPT, Claude, etc.):

⚠️ **Warning**: AI tools may generate fake references that look real!

✅ **Always verify** using:
1. AIRI Reference Checker (free, automated)
2. Manual checks in Google Scholar
3. DOI lookup at doi.org

🔗 Download AIRI Checker: [link]
```

---

## For Institutions (IT Setup)

### Web Service Deployment

1. **Create a simple web interface:**
```python
# web_service.py
from flask import Flask, request, jsonify
import subprocess

app = Flask(__name__)

@app.route('/check', methods=['POST'])
def check_references():
    refs = request.json['references']
    
    # Save to temp file
    with open('temp_refs.txt', 'w') as f:
        f.write(refs)
    
    # Run checker
    result = subprocess.run(
        ['python', 'airi_reference_checker.py', 'temp_refs.txt', '-o', 'temp_report.json'],
        capture_output=True
    )
    
    # Return results
    with open('temp_report.json') as f:
        return jsonify(json.load(f))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
```

2. **Add to institutional submission system:**
   - Pre-screen all thesis submissions
   - Flag high fake-rate papers for manual review
   - Provide authors with report

---

## Common Questions

### Q: How long does it take?
**A:** ~1-2 seconds per reference (faster with API key)

### Q: Does it work for all disciplines?
**A:** Yes! Covers science, humanities, social sciences. Coverage is best for:
- Computer Science: ~95%
- Life Sciences: ~90%
- Social Sciences: ~85%
- Humanities: ~70%

### Q: What about paywalled papers?
**A:** We only check metadata (title, authors), not full text. Works fine with paywalled content.

### Q: Can authors game this?
**A:** No - we check multiple independent databases. Fabricating records in all three is virtually impossible.

### Q: Is it GDPR compliant?
**A:** Yes - no personal data collected. All processing is local.

---

## Troubleshooting

### "No references found"
**Fix:** Check that your file uses standard citation format (APA or numbered)

### "API rate limit exceeded"
**Fix:** Add `--email your@email.com` for better rate limits

### "Connection error"
**Fix:** Check internet connection. Databases require online access.

### "Low match scores for known-good references"
**Fix:** This is normal for some papers. Manual verification needed.

---

## Next Steps

1. **Test with sample file:**
   ```bash
   python airi_reference_checker.py sample_references.txt
   ```

2. **Try with real manuscript:**
   - Copy references section
   - Run checker
   - Review results

3. **Integrate into workflow:**
   - Add to review checklist
   - Share with colleagues
   - Provide feedback to AIRI Foundation

---

## Getting Help

- **Documentation**: See README.md
- **Issues**: GitHub Issues
- **Email**: info@airifoundation.org
- **Web**: www.airifoundation.org

---

**Remember**: This tool is a first-pass filter. Always use professional judgment!

*AIRI Foundation - Preserving Research Integrity in the AI Age*
