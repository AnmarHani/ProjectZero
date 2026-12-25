# Fields that calculate

A **Formula** field works out its value from other fields and keeps it up to date.

1. In the project settings open **Custom fields** and choose **Add field**, then **Formula**.
2. Write the calculation. Type `{` to pick a field, or start typing the name of a function.
3. Choose a work item under **Try it on** to see the result. **Show me** leads to a mistake.
4. Save. Existing items are calculated in the background, which may take a minute.

## Examples

| Formula                              | Gives                                    |
| ------------------------------------ | ---------------------------------------- |
| `ROUND({Estimated price} * 1.15, 2)` | The price with 15% tax                   |
| `{Logged time} * 60`                 | The minutes logged on the item           |
| `SUMCHILDREN({Logged time})`         | The hours logged on its direct sub-items |

**Logged time** counts finished entries in hours, so 90 minutes are 1.5. A running timer counts once it is stopped.

## Who sees the result

Only people who can see every field that the formula uses. If one of them is hidden from you, somebody who sees them all has to change the formula. The result itself cannot be edited.

## Sort and group

Formula fields can be columns in a table, sorted from the column header, and used under **Group by** when their result is a choice, a date, a checkbox or a person. A card on a board does not move between groups of a formula field. Change the fields it is calculated from.
