---
title: Call a web address and go on by its answer
words: api, call an api, web address, http, rest, web service, request to a server, status code, 404, 500, 200, success, failed, branch by status, response, wildcard, error from a service
page: /{workspace}/automations
---

Add the step **Call a web address** to an automation. Enter the address and what to send. Choose a connection if a key is needed.

The step has two ways on:

- **Success**, for every status code from 200 to 299
- **Failed**, for everything else, also when no answer comes

For other ways, choose **Add status code** and enter a code such as 404. A star is any digit: 4\** means 400 to 499, and *04 means 404, 504 and so on. Put commas between several codes. The first that fits is taken.

Later steps can use the status, the answer and, after **Failed**, the reason. If no step follows **Failed**, the run stops there with an error.
