You can create now the recurrent events directly from the partners by
clicking next smart button:

![image](../static/img/smart_button.png)

By default the recurrence has no end date (**Forever**). With or
without end date, its events are created only for the months of the
settings field **Sale Planner Forward Months**, and a monthly scheduled
action creates the missing events up to the end of those months (the
month that comes into them on each run), up to the end date if any.

A recurrence can follow a cycle with **Advanced cycle**: the events of
**Cycle periods** periods (weeks for a weekly recurrence) are kept, then
the events of **Skipped periods** periods are skipped, and so on. For
example, a customer visited one week and called by phone the next two
weeks has a visit recurrence with 1 cycle period and 2 skipped periods,
and a call recurrence starting the next week with 2 cycle periods and 1
skipped period. The cycle starts in the week of the first event and goes
on when the recurrence is split, for example to give the next visits to
another salesperson. Changing the cycle of the following events starts
the new cycle in the changed event.

You can manage this new recurrent events from *Calendar planner* menu
entry.

![image](../static/img/menu_entry.png)

On the first window, you will find a summary of the events that the user
has to do today, with their orders, payments and issues so far. It can be
marked as done or cancelled when the day is over.

By going to *Calendar planner \> Calendar events* you will have two
options:

1.  View the calendar events related to your user (*My Calendar*).
2.  View the next pending event of every recurrence (*Recurrent
    calendar events*). A change of the repetition or of the end date of
    a planner event applies from that event on, keeping the past events
    of the recurrence, so it is done from the next event: the form does
    not ask which events to change. A change of the time applies to that
    event only.

Finally on *Calendar planner \> Wizards* you will have again two
options:

1.  You can change the hour of the next event of a recurrence and the
    following ones by using *Sale planner calendar wizard*.
2.  You can change the salesperson assigned to events related to a
    period of time by using the wizard *Reassignment of salesperson*.
    The events from **New end** on go back to the current salesperson.
    Without a new end, checking **Assign New Salesperson To Partner**
    and **Unsuscribe Old Salesperson** removes the old salesperson from
    the followers of the customer, and from its orders and invoices on
    the new start date.
