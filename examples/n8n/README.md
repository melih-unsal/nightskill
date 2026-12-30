# nightskill in an n8n workflow

n8n reads a price list, sends the rows that have a product number to nightskill, and nightskill types them into the website. What became of each row goes back to n8n.

You need n8n on your own computer or server, and nightskill on the same machine, with the flow taught there once.

1. Install nightskill where n8n runs: `pip install "nightskill[lite]"`. Teach the flow in the [app](https://nightskill.web.app/docs/app/): do it once by hand. Its name for n8n is the title in small letters with dashes: "Change a price" is `change-a-price`.
2. Put `nightskill_table.py` and your list `new-prices.csv` in the folder `/files`.
3. Start n8n in that folder and allow the Execute Command node, which is off since n8n 2, and the folder:

   ```bash
   cd /files
   NODES_EXCLUDE='[]' N8N_RESTRICT_FILE_ACCESS_TO=/files n8n start
   ```

4. Import `workflow.json`. In the node **nightskill**, change the name of the flow. In **Search and price**, the names on the left are those of the values that the flow asks for.

Good to know:

- The Execute Command node can run any command on the machine. Allow it only on an n8n that is yours alone.
- Rows without a product number go to the lower branch. It ends in an empty node: put your own there, such as an e-mail or a chat message.
- A row that is done is not done twice when the same file comes again.
- A row whose value is on the site already comes back as `unsure` when the site has nothing to save then.
- It ran with n8n 2.50.22 and a test Odoo with made-up data: 12 rows in 48 seconds, no model.
